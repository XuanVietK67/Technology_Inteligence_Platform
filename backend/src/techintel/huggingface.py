"""HF Daily Papers metrics, arXiv enrichment, and GitHub code relations."""

import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select, update

from techintel import arxiv, db
from techintel.arxiv import links, published, relate, resolve_links
from techintel.keys import arxiv_key
from techintel.models import SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

logger = logging.getLogger(__name__)
_PAPER_ID = re.compile(r"\d{4}\.\d{4,5}")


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
                    published_at=published(paper.get("publishedAt")),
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

        arxiv.write_papers(
            session,
            arxiv_client,
            github_client,
            [pid for pid in papers if pid not in known],
            {pid: item["paper"].get("githubRepo") for pid, item in papers.items()},
            hf_records,
            seen_at,
            sleep_first=False,
        )

        for pid in papers:
            if pid not in known:
                continue
            hf_url = papers[pid]["paper"].get("githubRepo")
            if not hf_url or hf_url == old_repos.get(pid):
                continue
            resolved = resolve_links(
                session, github_client, pid, links({}, hf_url), seen_at
            )
            if resolved is not None:
                for repo_key, _ in resolved:
                    relate(session, pid, repo_key, hf_records[pid])
                session.commit()
    return len(papers)
