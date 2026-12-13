"""arXiv RSS collection, batched metadata lookup, and shared paper writes."""

import logging
import re
import time
from collections.abc import Sequence
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from techintel import db, github
from techintel.keys import GitHubRepoRef, arxiv_key, key_for_url
from techintel.models import Checkpoint, Document, DocumentRelation, SourceRecord
from techintel.store import DocumentIn, RecordIn, save_checkpoint, upsert

logger = logging.getLogger(__name__)
CATEGORIES = ("cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.SE", "stat.ML")
_RSS_ID = re.compile(r"oai:arXiv\.org:(\d{4}\.\d{4,5})v\d+")
_GITHUB_LINK = re.compile(
    r"(?<![\w.-])(?:https?://)?(?:www\.)?github\.com/([\w.-]+)/([\w.-]+)"
)

_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
_ENTRY_ID = re.compile(r"https?://arxiv\.org/abs/\d{4}\.\d{4,5}v\d+")
_OAI_NS = {"oai": "http://www.openarchives.org/OAI/2.0/"}
_OAI_ID = re.compile(r"oai:arXiv\.org:(\d{4}\.\d{4,5})")


def make_rss_client() -> httpx.Client:
    return httpx.Client(
        base_url="https://rss.arxiv.org", timeout=60, follow_redirects=True
    )


def make_client() -> httpx.Client:
    return httpx.Client(
        base_url="https://export.arxiv.org/api", timeout=60, follow_redirects=True
    )


def make_oai_client() -> httpx.Client:
    return httpx.Client(
        base_url="https://oaipmh.arxiv.org", timeout=120, follow_redirects=True
    )


def _get_oai(
    client: httpx.Client, params: dict[str, str], *, sleep_first: bool
) -> httpx.Response:
    if sleep_first:
        time.sleep(3)
    for attempt in range(6):
        response = client.get("/oai", params=params)
        if response.status_code not in (503, 429) or attempt == 5:
            response.raise_for_status()
            return response
        retry_after = response.headers.get("Retry-After", "").strip()
        delay = max(3, int(retry_after)) if re.fullmatch(r"[0-9]+", retry_after) else 30
        time.sleep(delay)
    raise AssertionError("Unreachable OAI retry state")


def _read_oai_page(
    response: httpx.Response, category: str
) -> tuple[list[str], str | None, str | None]:
    root = ET.fromstring(response.content)
    error = root.find("oai:error", _OAI_NS)
    if error is not None:
        return [], None, error.get("code", "unknown")
    ids: dict[str, None] = {}
    for header in root.findall("oai:ListRecords/oai:record/oai:header", _OAI_NS):
        if header.get("status") == "deleted":
            continue
        identifier = (
            header.findtext("oai:identifier", namespaces=_OAI_NS) or ""
        ).strip()
        match = _OAI_ID.fullmatch(identifier)
        if match is None:
            logger.warning(
                "Skipping invalid arXiv OAI identifier %s in %s", identifier, category
            )
            continue
        ids.setdefault(match[1], None)
    token = root.findtext("oai:ListRecords/oai:resumptionToken", namespaces=_OAI_NS)
    return list(ids), token or None, None


def backfill(
    oai_client: httpx.Client,
    arxiv_client: httpx.Client,
    github_client: httpx.Client,
    from_date: date,
    until_date: date,
    categories: Sequence[str],
    seen_at: datetime,
) -> int:
    """Harvest OAI IDs and checkpoint each page after shared metadata writes."""
    if from_date > until_date:
        raise ValueError("from_date must be on or before until_date")
    for category in categories:
        if category not in CATEGORIES:
            raise ValueError(f"Unknown arXiv category: {category}")

    papers: set[str] = set()
    total_missing = 0
    requested = False
    with db.SessionLocal() as session:
        for category in dict.fromkeys(categories):
            scope = f"oai:{category}:{from_date.isoformat()}:{until_date.isoformat()}"
            checkpoint = session.get(Checkpoint, ("arxiv", scope))
            cursor = checkpoint.cursor if checkpoint is not None else None
            checkpoint_token = cursor is not None
            archive, sub = category.split(".")
            initial_params = {
                "verb": "ListRecords",
                "metadataPrefix": "arXiv",
                "set": f"{archive}:{archive}:{sub}",
                "from": from_date.isoformat(),
                "until": until_date.isoformat(),
            }
            session.commit()
            while True:
                params = (
                    {"verb": "ListRecords", "resumptionToken": cursor}
                    if cursor is not None
                    else initial_params
                )
                response = _get_oai(oai_client, params, sleep_first=requested)
                requested = True
                ids, next_cursor, error = _read_oai_page(response, category)
                if error == "badResumptionToken" and checkpoint_token:
                    logger.warning(
                        "Restarting arXiv OAI category %s: expired checkpoint token",
                        category,
                    )
                    cursor = None
                    checkpoint_token = False
                    continue
                if error is not None and error != "noRecordsMatch":
                    raise RuntimeError(f"arXiv OAI error in {category}: {error}")
                checkpoint_token = False
                papers.update(ids)
                known = set(
                    session.scalars(
                        select(SourceRecord.external_id).where(
                            SourceRecord.source == "arxiv",
                            SourceRecord.external_id.in_(ids),
                        )
                    )
                )
                write_papers(
                    session,
                    arxiv_client,
                    github_client,
                    [pid for pid in ids if pid not in known],
                    {},
                    {},
                    seen_at,
                    sleep_first=True,
                )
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
                    logger.warning("arXiv OAI %s: %s missing papers", category, missing)
                    total_missing += missing
                save_checkpoint(session, "arxiv", scope, next_cursor, seen_at)
                session.commit()
                if next_cursor is None:
                    break
                cursor = next_cursor
    if total_missing:
        raise RuntimeError(f"arXiv backfill: {total_missing} missing papers")
    return len(papers)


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
