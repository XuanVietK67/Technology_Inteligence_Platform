"""HF Hub model/dataset metrics, topics, and cited arXiv papers."""

import logging
import re
import time
from datetime import datetime
from typing import Any

import httpx
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from techintel import arxiv, db
from techintel.keys import arxiv_key
from techintel.models import Document, DocumentRelation, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

logger = logging.getLogger(__name__)
_ARXIV_TAG = re.compile(r"arxiv:(\d{4}\.\d{4,5})(?:v\d+)?")
_PLATFORM_TAGS = {
    "endpoints_compatible",
    "autotrain_compatible",
    "text-generation-inference",
    "text-embeddings-inference",
    "eval-results",
    "model-index",
    "custom_code",
}


def _fetch_items(
    client: httpx.Client, papers: list[str]
) -> dict[tuple[str, str], dict[str, Any]]:
    requests = [
        (kind, {"sort": sort, "direction": "-1", "limit": "1000"})
        for kind in ("model", "dataset")
        for sort in ("likes", "downloads")
    ]
    requests.extend(
        (
            kind,
            {
                "filter": f"arxiv:{pid}",
                "sort": "likes",
                "direction": "-1",
                "limit": "5",
            },
        )
        for pid in papers
        for kind in ("model", "dataset")
    )
    items: dict[tuple[str, str], dict[str, Any]] = {}
    for index, (kind, params) in enumerate(requests):
        if index:
            time.sleep(1)
        response = client.get(f"/{kind}s", params=params)
        response.raise_for_status()
        page = response.json()
        if not isinstance(page, list):
            raise ValueError("HF Hub response must be a list")
        for item in page:
            if not isinstance(item, dict) or any(
                not isinstance(item.get(field), str) or not item[field]
                for field in ("_id", "id")
            ):
                logger.warning("Skipping invalid HF Hub %s item %s", kind, item)
                continue
            items.setdefault((kind, item["_id"]), item)
    return items


def _published(value: Any) -> datetime | None:
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    return None


def collect(
    hf_client: httpx.Client,
    arxiv_client: httpx.Client,
    github_client: httpx.Client,
    seen_at: datetime,
) -> int:
    with db.SessionLocal() as session:
        papers = list(
            session.scalars(
                select(SourceRecord.external_id)
                .where(
                    SourceRecord.source == "hf_daily_papers",
                    SourceRecord.tracking_stopped_at.is_(None),
                )
                .order_by(SourceRecord.external_id)
            )
        )

    # Complete every HF request before writes or arXiv/GitHub lookups.
    items = _fetch_items(hf_client, papers)
    with db.SessionLocal() as session:
        records: dict[str, int] = {}
        citations: dict[str, list[str]] = {}
        for (kind, oid), item in items.items():
            external_id = f"{kind}:{oid}"
            path = "datasets/" if kind == "dataset" else ""
            url = f"https://huggingface.co/{path}{item['id']}"
            description = item.get("description") if kind == "dataset" else None
            description = (
                " ".join(description.split()) or None
                if isinstance(description, str)
                else None
            )
            raw_tags = item.get("tags")
            tags = (
                [tag for tag in raw_tags if isinstance(tag, str)]
                if isinstance(raw_tags, list)
                else []
            )
            citations[external_id] = list(
                dict.fromkeys(
                    match[1] for tag in tags if (match := _ARXIV_TAG.fullmatch(tag))
                )
            )
            records[external_id] = upsert(
                session,
                DocumentIn(
                    canonical_key=f"hf_{kind}:{oid}",
                    type=kind,
                    title=item["id"],
                    canonical_url=url,
                    description=description,
                    topics=[
                        tag
                        for tag in tags
                        if ":" not in tag and tag.strip().lower() not in _PLATFORM_TAGS
                    ],
                    published_at=_published(item.get("createdAt")),
                ),
                RecordIn(
                    source="hf_hub",
                    external_id=external_id,
                    source_url=url,
                    metadata=item,
                    metrics={
                        metric: value if type(value := item.get(metric)) is int else 0
                        for metric in ("likes", "downloads")
                    },
                ),
                seen_at,
            )
        session.commit()

        session.execute(
            update(SourceRecord)
            .where(
                SourceRecord.source == "hf_hub",
                SourceRecord.tracking_stopped_at.is_(None),
                SourceRecord.external_id.not_in(records),
            )
            .values(tracking_stopped_at=seen_at)
            .execution_options(synchronize_session=False)
        )
        session.execute(
            update(SourceRecord)
            .where(
                SourceRecord.source == "hf_hub",
                SourceRecord.tracking_stopped_at.is_not(None),
                SourceRecord.external_id.in_(records),
            )
            .values(tracking_stopped_at=None)
            .execution_options(synchronize_session=False)
        )
        session.commit()

        # Enrichment may fail after HF records and tracking have been committed.
        cited_ids = list(
            dict.fromkeys(pid for ids in citations.values() for pid in ids)
        )
        known = set(
            session.scalars(
                select(SourceRecord.external_id).where(
                    SourceRecord.source == "arxiv",
                    SourceRecord.external_id.in_(cited_ids),
                )
            )
        )
        arxiv.write_papers(
            session,
            arxiv_client,
            github_client,
            [pid for pid in cited_ids if pid not in known],
            {},
            {},
            seen_at,
            sleep_first=False,
        )
        paper_documents = {
            key: document_id
            for key, document_id in session.execute(
                select(Document.canonical_key, Document.id).where(
                    Document.canonical_key.in_([arxiv_key(pid) for pid in cited_ids])
                )
            )
        }
        hub_documents = {
            record_id: document_id
            for record_id, document_id in session.execute(
                select(SourceRecord.id, SourceRecord.document_id).where(
                    SourceRecord.id.in_(records.values())
                )
            )
        }
        for external_id, ids in citations.items():
            for pid in ids:
                paper_id = paper_documents.get(arxiv_key(pid))
                if paper_id is not None:
                    record_id = records[external_id]
                    session.execute(
                        insert(DocumentRelation)
                        .values(
                            from_document_id=hub_documents[record_id],
                            to_document_id=paper_id,
                            relation_type="cites",
                            confidence=1.0,
                            found_in_record_id=record_id,
                        )
                        .on_conflict_do_nothing()
                    )
        session.commit()
    return len(items)
