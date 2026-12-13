"""arXiv RSS collection, batched metadata lookup, and shared paper writes."""

import logging
import re
import time
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from techintel import db, github
from techintel.keys import GitHubRepoRef, arxiv_key, key_for_url
from techintel.models import Document, DocumentRelation, SourceRecord
from techintel.store import DocumentIn, RecordIn, save_checkpoint, upsert

logger = logging.getLogger(__name__)
CATEGORIES = ("cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.SE", "stat.ML")
_RSS_ID = re.compile(r"oai:arXiv\.org:(\d{4}\.\d{4,5})v\d+")
_GITHUB_LINK = re.compile(
    r"(?<![\w.-])(?:https?://)?(?:www\.)?github\.com/([\w.-]+)/([\w.-]+)"
)

_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
_ENTRY_ID = re.compile(r"https?://arxiv\.org/abs/\d{4}\.\d{4,5}v\d+")


def make_rss_client() -> httpx.Client:
    return httpx.Client(
        base_url="https://rss.arxiv.org", timeout=60, follow_redirects=True
    )


def make_client() -> httpx.Client:
    return httpx.Client(
        base_url="https://export.arxiv.org/api", timeout=60, follow_redirects=True
    )


def fetch(client: httpx.Client, ids: list[str]) -> dict[str, dict[str, Any]]:
    response = client.get(
        "/query", params={"id_list": ",".join(ids), "max_results": len(ids)}
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    papers: dict[str, dict[str, Any]] = {}
    for entry in root.findall("atom:entry", _NS):
        entry_id = entry.findtext("atom:id", namespaces=_NS)
        if entry_id is None or not _ENTRY_ID.fullmatch(entry_id):
            continue
        pid = arxiv_key(entry_id.rsplit("/", 1)[-1]).removeprefix("arxiv:")
        if pid not in ids:
            continue
        primary = entry.find("arxiv:primary_category", _NS)
        papers[pid] = {
            "id": entry_id,
            **{
                field: entry.findtext(f"atom:{field}", namespaces=_NS)
                for field in ("title", "summary", "published", "updated")
            },
            "authors": [
                author.findtext("atom:name", namespaces=_NS)
                for author in entry.findall("atom:author", _NS)
            ],
            "categories": [
                category.get("term") for category in entry.findall("atom:category", _NS)
            ],
            "primary_category": primary.get("term") if primary is not None else None,
            **{
                field: entry.findtext(f"arxiv:{field}", namespaces=_NS)
                for field in ("comment", "doi", "journal_ref")
            },
        }
    return papers


def _read_feed(client: httpx.Client, category: str) -> tuple[list[str], str | None]:
    response = client.get(f"/rss/{category}")
    response.raise_for_status()
    root = ET.fromstring(response.content)
    date = root.findtext("channel/pubDate")
    try:
        cursor = parsedate_to_datetime(date).date().isoformat() if date else None
    except (ValueError, TypeError):
        cursor = None
    ids: dict[str, None] = {}
    for item in root.findall("channel/item"):
        if item.findtext("arxiv:announce_type", namespaces=_NS) not in ("new", "cross"):
            continue
        guid = (item.findtext("guid") or "").strip()
        match = _RSS_ID.fullmatch(guid)
        if match is None:
            logger.warning("Skipping invalid arXiv RSS guid %s in %s", guid, category)
            continue
        ids.setdefault(match[1], None)
    return list(ids), cursor


def collect(
    rss_client: httpx.Client,
    arxiv_client: httpx.Client,
    github_client: httpx.Client,
    seen_at: datetime,
) -> int:
    # Read every feed before opening the write session: a feed error aborts the run.
    feeds: dict[str, tuple[list[str], str | None]] = {}
    papers: dict[str, None] = {}
    for index, category in enumerate(CATEGORIES):
        if index:
            time.sleep(3)
        ids, cursor = _read_feed(rss_client, category)
        feeds[category] = (ids, cursor)
        papers.update(dict.fromkeys(ids))

    with db.SessionLocal() as session:
        known = set(
            session.scalars(
                select(SourceRecord.external_id).where(
                    SourceRecord.source == "arxiv",
                    SourceRecord.external_id.in_(papers),
                )
            )
        )
        write_papers(
            session,
            arxiv_client,
            github_client,
            [pid for pid in papers if pid not in known],
            {},
            {},
            seen_at,
            sleep_first=True,
        )
        for category, (ids, cursor) in feeds.items():
            present = set(
                session.scalars(
                    select(SourceRecord.external_id).where(
                        SourceRecord.source == "arxiv",
                        SourceRecord.external_id.in_(ids),
                    )
                )
            )
            missing = len(set(ids) - present)
            if missing:
                logger.warning(
                    "Keeping arXiv checkpoint for %s: %s missing papers",
                    category,
                    missing,
                )
                continue
            save_checkpoint(session, "arxiv", f"rss:{category}", cursor, seen_at)
            session.commit()
    return len(papers)


def _repo_ref(url: str | None) -> GitHubRepoRef | None:
    if not url:
        return None
    try:
        ref = key_for_url(url)
    except ValueError:
        return None
    return ref if isinstance(ref, GitHubRepoRef) else None


def links(meta: dict[str, Any], hf_url: str | None) -> dict[GitHubRepoRef, bool]:
    # Insertion order determines resolution order; True attributes a link to arXiv.
    found: dict[GitHubRepoRef, bool] = {}
    for text in (meta.get("summary"), meta.get("comment")):
        for match in _GITHUB_LINK.finditer(text or ""):
            owner, name = match.groups()
            ref = _repo_ref(f"https://github.com/{owner}/{name.rstrip('.')}")
            if ref is not None:
                found.setdefault(ref, True)
    ref = _repo_ref(hf_url)
    if ref is not None:
        found.setdefault(ref, False)
    return found


def resolve_links(
    session: Session,
    client: httpx.Client,
    pid: str,
    refs: dict[GitHubRepoRef, bool],
    seen_at: datetime,
) -> list[tuple[str, bool]] | None:
    resolved: list[tuple[str, bool]] = []
    for ref, in_arxiv in refs.items():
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


def relate(session: Session, pid: str, repo_key: str, record_id: int) -> None:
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


def published(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def write_papers(
    session: Session,
    arxiv_client: httpx.Client,
    github_client: httpx.Client,
    new_ids: list[str],
    hf_urls: dict[str, str | None],
    hf_records: dict[str, int],
    seen_at: datetime,
    *,
    sleep_first: bool,
) -> None:
    """Fetch missing metadata and write papers with their code relations."""
    for offset in range(0, len(new_ids), 100):
        session.commit()
        if sleep_first or offset:
            time.sleep(3)
        batch = new_ids[offset : offset + 100]
        try:
            entries = fetch(arxiv_client, batch)
        except (httpx.HTTPError, ET.ParseError) as exc:
            logger.warning("Could not fetch arXiv batch %s: %s", batch, exc)
            continue
        for pid, meta in entries.items():
            paper_links = links(meta, hf_urls.get(pid))
            resolved = resolve_links(session, github_client, pid, paper_links, seen_at)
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
                    published_at=published(meta["published"]),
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
                relate(
                    session,
                    pid,
                    repo_key,
                    record_id if in_arxiv else hf_records[pid],
                )
            session.commit()
