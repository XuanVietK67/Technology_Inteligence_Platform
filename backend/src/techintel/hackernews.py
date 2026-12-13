"""Hacker News discovery and metric refresh within a 48-hour tracking window."""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from techintel import db, github
from techintel.keys import GitHubRepoRef, hn_key, key_for_url, url_key
from techintel.models import Document, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

logger = logging.getLogger(__name__)


def make_client() -> httpx.Client:
    return httpx.Client(base_url="https://hacker-news.firebaseio.com/v0", timeout=30)


def _fetch_item(client: httpx.Client, item_id: str) -> dict[str, Any] | None:
    try:
        response = client.get(f"/item/{item_id}.json")
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Could not fetch HN item %s: %s", item_id, exc)
        return None


def _canonical_key(
    session: Session,
    client: httpx.Client,
    item: dict[str, Any],
    seen_at: datetime,
) -> str:
    url = item.get("url")
    existing = session.execute(
        select(Document.canonical_key, SourceRecord.meta)
        .join(SourceRecord, SourceRecord.document_id == Document.id)
        .where(
            SourceRecord.source == "hackernews",
            SourceRecord.external_id == str(item["id"]),
        )
    ).one_or_none()
    # Release the read transaction before the resolver can wait on rate limits.
    session.commit()
    if existing is not None and existing.meta.get("url") == url:
        return existing.canonical_key
    if not url:
        return hn_key(item["id"])
    key = key_for_url(url)
    if isinstance(key, GitHubRepoRef):
        return github.resolve_repo(session, client, key, seen_at) or url_key(url)
    return key


def collect(
    hn_client: httpx.Client,
    github_client: httpx.Client,
    seen_at: datetime,
    max_workers: int = 10,
) -> int:
    response = hn_client.get("/topstories.json")
    response.raise_for_status()
    top_ids = [str(item_id) for item_id in response.json()[:500]]
    with db.SessionLocal() as session:
        records = session.execute(
            select(SourceRecord.external_id, SourceRecord.tracking_stopped_at).where(
                SourceRecord.source == "hackernews",
                or_(
                    SourceRecord.tracking_stopped_at.is_(None),
                    SourceRecord.external_id.in_(top_ids),
                ),
            )
        ).all()
    tracked_ids = [
        row.external_id for row in records if row.tracking_stopped_at is None
    ]
    stopped_ids = {
        row.external_id for row in records if row.tracking_stopped_at is not None
    }
    item_ids = [
        item_id
        for item_id in dict.fromkeys(top_ids + tracked_ids)
        if item_id not in stopped_ids
    ]
    cutoff = (seen_at - timedelta(hours=48)).timestamp()
    written = 0
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        items = executor.map(lambda item_id: _fetch_item(hn_client, item_id), item_ids)
        with db.SessionLocal() as session:
            for item in items:
                if (
                    item is None
                    or item.get("type") != "story"
                    or item.get("dead")
                    or item.get("deleted")
                    or not item.get("title")
                    or item.get("time") is None
                    or item["time"] <= cutoff
                ):
                    continue
                try:
                    key = _canonical_key(session, github_client, item, seen_at)
                except (ValueError, httpx.HTTPError) as exc:
                    logger.warning("Could not attach HN story %s: %s", item["id"], exc)
                    session.rollback()
                    continue
                source_url = f"https://news.ycombinator.com/item?id={item['id']}"
                prefix = key.partition(":")[0]
                upsert(
                    session,
                    DocumentIn(
                        canonical_key=key,
                        type={
                            "github": "repo",
                            "arxiv": "paper",
                            "url": "link",
                            "hn": "story",
                        }[prefix],
                        title=item["title"],
                        canonical_url=item.get("url") or source_url,
                        published_at=(
                            datetime.fromtimestamp(item["time"], UTC)
                            if prefix in {"hn", "url"}
                            else None
                        ),
                    ),
                    RecordIn(
                        source="hackernews",
                        external_id=str(item["id"]),
                        source_url=source_url,
                        metadata={k: v for k, v in item.items() if k != "kids"},
                        metrics={
                            "points": item.get("score", 0),
                            "comments": item.get("descendants", 0),
                        },
                    ),
                    seen_at,
                )
                session.commit()
                written += 1
            session.execute(
                update(SourceRecord)
                .where(
                    SourceRecord.source == "hackernews",
                    SourceRecord.tracking_stopped_at.is_(None),
                    SourceRecord.meta["time"].as_float() <= cutoff,
                )
                .values(tracking_stopped_at=seen_at)
                .execution_options(synchronize_session=False)
            )
            session.commit()
    return written
