"""GitHub discovery, metric refresh, and repository resolution."""

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import Integer, func, select, update
from sqlalchemy.orm import Session

from techintel import db
from techintel.config import get_settings
from techintel.keys import GitHubRepoRef, github_key
from techintel.models import MetricSnapshot, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

logger = logging.getLogger(__name__)

_REFRESH_QUERY = """
query RefreshRepositories($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on Repository {
      id: databaseId
      node_id: id
      full_name: nameWithOwner
      html_url: url
      description
      created_at: createdAt
      stargazers_count: stargazerCount
      forks_count: forkCount
      repositoryTopics(first: 20) { nodes { topic { name } } }
    }
  }
}
"""


def make_client(token: str | None = None) -> httpx.Client:
    if token is None:
        configured = get_settings().github_token
        token = configured.get_secret_value() if configured is not None else None
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required for the GitHub collector")
    return httpx.Client(
        base_url="https://api.github.com",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30,
        follow_redirects=True,
    )


def request(
    client: httpx.Client, method: str, url: str, **kwargs: Any
) -> httpx.Response:
    for attempt in range(4):
        response = client.request(method, url, **kwargs)
        limited = response.status_code in {403, 429}
        delay: float
        if limited and "retry-after" in response.headers:
            delay = int(response.headers["retry-after"])
        elif response.headers.get("x-ratelimit-remaining") == "0":
            reset = float(response.headers.get("x-ratelimit-reset", time.time()))
            delay = max(0, reset - time.time()) + 1
        elif limited and "rate limit" in response.text.lower():
            delay = 60
        else:
            return response
        if attempt == 3:
            response.raise_for_status()
            return response
        time.sleep(delay)
        if not limited:
            return response
    raise AssertionError("Unreachable rate-limit retry state")


def to_upsert(repo: dict[str, Any]) -> tuple[DocumentIn, RecordIn]:
    payload = dict(repo)
    if "repositoryTopics" in payload:
        payload["topics"] = [
            node["topic"]["name"] for node in payload.pop("repositoryTopics")["nodes"]
        ]
    published_at = datetime.fromisoformat(payload["created_at"]).astimezone(UTC)
    return (
        DocumentIn(
            canonical_key=github_key(payload["id"]),
            type="repo",
            title=payload["full_name"],
            canonical_url=payload["html_url"],
            description=payload.get("description"),
            topics=payload.get("topics", []),
            published_at=published_at,
        ),
        RecordIn(
            source="github",
            external_id=str(payload["id"]),
            source_url=payload["html_url"],
            metadata=payload,
            metrics={
                "stars": payload["stargazers_count"],
                "forks": payload["forks_count"],
            },
        ),
    )


def save_search_page(
    client: httpx.Client,
    start: datetime,
    end: datetime,
    page: int,
    seen_at: datetime,
    min_stars: int = 50,
) -> int:
    timestamp_format = "%Y-%m-%dT%H:%M:%SZ"
    start_iso = start.astimezone(UTC).strftime(timestamp_format)
    end_iso = end.astimezone(UTC).strftime(timestamp_format)
    response = request(
        client,
        "GET",
        "/search/repositories",
        params={
            "q": f"stars:>={min_stars} created:{start_iso}..{end_iso}",
            "per_page": 100,
            "page": page,
        },
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("incomplete_results"):
        logger.warning(
            "Incomplete GitHub search results for %s..%s", start_iso, end_iso
        )
    with db.SessionLocal() as session:
        for repo in payload["items"]:
            doc, rec = to_upsert(repo)
            upsert(session, doc, rec, seen_at)
        session.commit()
    return payload["total_count"]


def discover(
    client: httpx.Client,
    start: datetime,
    end: datetime,
    seen_at: datetime,
    min_stars: int = 50,
    save_page: Callable[
        [httpx.Client, datetime, datetime, int, datetime, int], int
    ] = save_search_page,
) -> None:
    start = start.astimezone(UTC).replace(microsecond=0)
    end = end.astimezone(UTC).replace(microsecond=0)
    total = save_page(client, start, end, 1, seen_at, min_stars)
    seconds = int((end - start).total_seconds())
    if total > 1000:
        if seconds > 1:
            midpoint = start + timedelta(seconds=seconds // 2)
            discover(client, start, midpoint, seen_at, min_stars, save_page)
            discover(
                client,
                midpoint + timedelta(seconds=1),
                end,
                seen_at,
                min_stars,
                save_page,
            )
            return
        logger.warning(
            "GitHub search exceeds 1000 results in %s..%s; capped", start, end
        )
    for page in range(2, (min(total, 1000) + 99) // 100 + 1):
        save_page(client, start, end, page, seen_at, min_stars)


def refresh_batch(client: httpx.Client, node_ids: list[str], seen_at: datetime) -> None:
    if len(node_ids) > 100:
        raise ValueError("GitHub refresh batches must contain at most 100 node IDs")
    response = request(
        client,
        "POST",
        "/graphql",
        json={"query": _REFRESH_QUERY, "variables": {"ids": node_ids}},
    )
    response.raise_for_status()
    payload = response.json()
    errors = payload.get("errors", [])
    if payload.get("data") is None or any(
        error.get("type") != "NOT_FOUND" for error in errors
    ):
        raise RuntimeError(f"GitHub GraphQL errors: {errors}")
    with db.SessionLocal() as session:
        for repo in payload["data"]["nodes"]:
            if repo is not None:
                doc, rec = to_upsert(repo)
                upsert(session, doc, rec, seen_at)
        session.commit()


def refresh(
    client: httpx.Client,
    seen_at: datetime,
    stop_threshold: int = 10,
    refresh_batch: Callable[[httpx.Client, list[str], datetime], None] = refresh_batch,
) -> int:
    node_id = SourceRecord.meta["node_id"].astext
    with db.SessionLocal() as session:
        node_ids = list(
            session.scalars(
                select(node_id)
                .where(
                    SourceRecord.source == "github",
                    SourceRecord.tracking_stopped_at.is_(None),
                    node_id.is_not(None),
                )
                .order_by(SourceRecord.id)
            )
        )
    for offset in range(0, len(node_ids), 100):
        refresh_batch(client, node_ids[offset : offset + 100], seen_at)
    with db.SessionLocal() as session:
        stopped = stop_tracking(session, seen_at, stop_threshold)
        session.commit()
    return stopped


def stop_tracking(session: Session, now: datetime, threshold: int = 10) -> int:
    cutoff = now - timedelta(days=7)
    baseline = (
        select(MetricSnapshot.value)
        .where(
            MetricSnapshot.source_record_id == SourceRecord.id,
            MetricSnapshot.metric_name == "stars",
            MetricSnapshot.collected_at <= cutoff,
        )
        .order_by(MetricSnapshot.collected_at.desc())
        .limit(1)
        .correlate(SourceRecord)
        .scalar_subquery()
    )
    statement = (
        update(SourceRecord)
        .where(
            SourceRecord.source == "github",
            SourceRecord.tracking_stopped_at.is_(None),
            func.coalesce(SourceRecord.tracking_started_at, SourceRecord.first_seen_at)
            <= cutoff,
            SourceRecord.metrics["stars"].astext.cast(Integer) - baseline < threshold,
        )
        .values(tracking_stopped_at=now)
    )
    session.flush()
    return session.connection().execute(statement).rowcount


def resolve_repo(
    session: Session, client: httpx.Client, ref: GitHubRepoRef, seen_at: datetime
) -> str | None:
    response = request(client, "GET", f"/repos/{ref.owner}/{ref.name}")
    if response.status_code in {404, 451}:
        return None
    response.raise_for_status()
    doc, rec = to_upsert(response.json())
    record_id = upsert(session, doc, rec, seen_at)
    session.execute(
        update(SourceRecord)
        .where(
            SourceRecord.id == record_id,
            SourceRecord.tracking_stopped_at.is_not(None),
        )
        .values(tracking_stopped_at=None, tracking_started_at=seen_at)
        .execution_options(synchronize_session=False)
    )
    return doc.canonical_key
