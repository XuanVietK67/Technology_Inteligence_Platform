"""HF Daily Papers metrics, arXiv enrichment, and GitHub code relations."""

import logging
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from techintel import arxiv, db, github
from techintel.keys import GitHubRepoRef, arxiv_key, key_for_url
from techintel.models import Document, DocumentRelation, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

logger = logging.getLogger(__name__)
_PAPER_ID = re.compile(r"\d{4}\.\d{4,5}")
_GITHUB_LINK = re.compile(
    r"(?<![\w.-])(?:https?://)?(?:www\.)?github\.com/([\w.-]+)/([\w.-]+)"
)


def make_client() -> httpx.Client:
    return httpx.Client(base_url="https://huggingface.co/api", timeout=30)


def _fetch_papers(client: httpx.Client, seen_at: datetime) -> dict[str, dict[str, Any]]:
    papers: dict[str, dict[str, Any]] = {}
    today = seen_at.astimezone(UTC).date()
    for days_ago in range(6, -1, -1):
        date = (today - timedelta(days=days_ago)).isoformat()
        page = 0
        while True:
            response = client.get(
                "/daily_papers", params={"date": date, "limit": 100, "p": page}
            )
            response.raise_for_status()
            items = response.json()
            if not isinstance(items, list):
                raise ValueError("HF Daily Papers response must be a list")
            for item in items:
                pid = item.get("paper", {}).get("id")
                if not isinstance(pid, str) or not _PAPER_ID.fullmatch(pid):
                    logger.warning("Skipping invalid HF paper ID %s", pid)
                    continue
                papers[pid] = item
            if len(items) < 100:
                break
            page += 1
    return papers


def _repo_ref(url: str | None) -> GitHubRepoRef | None:
    if not url:
        return None
    try:
        ref = key_for_url(url)
    except ValueError:
        return None
    return ref if isinstance(ref, GitHubRepoRef) else None


def _links(meta: dict[str, Any], hf_url: str | None) -> dict[GitHubRepoRef, bool]:
    # Insertion order determines resolution order; True attributes a link to arXiv.
    links: dict[GitHubRepoRef, bool] = {}
    for text in (meta.get("summary"), meta.get("comment")):
        for match in _GITHUB_LINK.finditer(text or ""):
            owner, name = match.groups()
            ref = _repo_ref(f"https://github.com/{owner}/{name.rstrip('.')}")
            if ref is not None:
                links.setdefault(ref, True)
    ref = _repo_ref(hf_url)
    if ref is not None:
        links.setdefault(ref, False)
    return links


def _resolve_links(
    session: Session,
    client: httpx.Client,
    pid: str,
    links: dict[GitHubRepoRef, bool],
    seen_at: datetime,
) -> list[tuple[str, bool]] | None:
    resolved: list[tuple[str, bool]] = []
    for ref, in_arxiv in links.items():
        session.commit()
        try:
            key = github.resolve_repo(session, client, ref, seen_at)
        except httpx.HTTPError as exc:
            session.rollback()
            logger.warning(
                "Could not attach paper %s to repo %s/%s: %s",
                pid,
                ref.owner,
                ref.name,
                exc,
            )
            return None
        session.commit()
        if key is not None:
            resolved.append((key, in_arxiv))
    return resolved


def _relate(session: Session, pid: str, repo_key: str, record_id: int) -> None:
    paper_id = session.scalar(
        select(Document.id).where(Document.canonical_key == arxiv_key(pid))
    )
    repo_id = session.scalar(
        select(Document.id).where(Document.canonical_key == repo_key)
    )
    session.execute(
        insert(DocumentRelation)
        .values(
            from_document_id=paper_id,
            to_document_id=repo_id,
            relation_type="has_code",
            confidence=1.0,
            found_in_record_id=record_id,
        )
        .on_conflict_do_nothing()
    )


def _published(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def collect(
    hf_client: httpx.Client,
    arxiv_client: httpx.Client,
    github_client: httpx.Client,
    seen_at: datetime,
) -> int:
    # Fetch the entire window before any write, so HF errors cannot leave a partial run.
    papers = _fetch_papers(hf_client, seen_at)
    first_day = (seen_at.astimezone(UTC).date() - timedelta(days=6)).isoformat()
    with db.SessionLocal() as session:
        old_repos = {
            row.external_id: row.meta.get("paper", {}).get("githubRepo")
            for row in session.execute(
                select(SourceRecord.external_id, SourceRecord.meta).where(
                    SourceRecord.source == "hf_daily_papers",
                    SourceRecord.external_id.in_(papers),
                )
            )
        }
        known = set(
            session.scalars(
                select(SourceRecord.external_id).where(
                    SourceRecord.source == "arxiv",
                    SourceRecord.external_id.in_(papers),
                )
            )
        )
        hf_records: dict[str, int] = {}
        for pid, item in papers.items():
            paper = item["paper"]
            hf_records[pid] = upsert(
                session,
                DocumentIn(
                    canonical_key=arxiv_key(pid),
                    type="paper",
                    title=paper["title"],
                    canonical_url=f"https://arxiv.org/abs/{pid}",
                    description=paper.get("summary"),
                    published_at=_published(paper.get("publishedAt")),
                ),
                RecordIn(
                    source="hf_daily_papers",
                    external_id=pid,
                    source_url=f"https://huggingface.co/papers/{pid}",
                    metadata=item,
                    metrics={
                        "upvotes": paper.get("upvotes", 0),
                        "comments": item.get("numComments", 0),
                    },
                ),
                seen_at,
            )
        session.commit()
        session.execute(
            update(SourceRecord)
            .where(
                SourceRecord.source == "hf_daily_papers",
                SourceRecord.tracking_stopped_at.is_(None),
                SourceRecord.meta["paper"]["submittedOnDailyAt"].astext < first_day,
            )
            .values(tracking_stopped_at=seen_at)
            .execution_options(synchronize_session=False)
        )
        session.commit()

        new_ids = [pid for pid in papers if pid not in known]
        for offset in range(0, len(new_ids), 100):
            session.commit()
            if offset:
                time.sleep(3)
            batch = new_ids[offset : offset + 100]
            try:
                entries = arxiv.fetch(arxiv_client, batch)
            except (httpx.HTTPError, ET.ParseError) as exc:
                logger.warning("Could not fetch arXiv batch %s: %s", batch, exc)
                continue
            for pid, meta in entries.items():
                links = _links(meta, papers[pid]["paper"].get("githubRepo"))
                resolved = _resolve_links(session, github_client, pid, links, seen_at)
                if resolved is None:
                    continue
                record_id = upsert(
                    session,
                    DocumentIn(
                        canonical_key=arxiv_key(pid),
                        type="paper",
                        title=" ".join((meta["title"] or "").split()),
                        canonical_url=f"https://arxiv.org/abs/{pid}",
                        description=" ".join((meta["summary"] or "").split()),
                        topics=meta["categories"],
                        published_at=_published(meta["published"]),
                    ),
                    RecordIn(
                        source="arxiv",
                        external_id=pid,
                        source_url=f"https://arxiv.org/abs/{pid}",
                        metadata=meta,
                        metrics={},
                    ),
                    seen_at,
                )
                for repo_key, in_arxiv in resolved:
                    _relate(
                        session,
                        pid,
                        repo_key,
                        record_id if in_arxiv else hf_records[pid],
                    )
                session.commit()

        for pid in papers:
            if pid not in known:
                continue
            hf_url = papers[pid]["paper"].get("githubRepo")
            if not hf_url or hf_url == old_repos.get(pid):
                continue
            resolved = _resolve_links(
                session, github_client, pid, _links({}, hf_url), seen_at
            )
            if resolved is not None:
                for repo_key, _ in resolved:
                    _relate(session, pid, repo_key, hf_records[pid])
                session.commit()
    return len(papers)
