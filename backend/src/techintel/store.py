"""Idempotent document and source-record writes within the caller's transaction."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import case, func, literal_column, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from techintel.models import Checkpoint, Document, MetricSnapshot, SourceRecord

HOME_SOURCE = {
    "repo": "github",
    "paper": "arxiv",
    "model": "hf_hub",
    "dataset": "hf_hub",
    "article": "blog",
}


def save_checkpoint(
    session: Session,
    source: str,
    scope: str,
    cursor: str | None,
    success_at: datetime,
) -> None:
    stmt = insert(Checkpoint).values(
        source=source, scope=scope, cursor=cursor, last_success_at=success_at
    )
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[Checkpoint.source, Checkpoint.scope],
            set_={
                "cursor": stmt.excluded.cursor,
                "last_success_at": stmt.excluded.last_success_at,
            },
        )
    )


@dataclass
class DocumentIn:
    canonical_key: str
    type: str
    title: str
    canonical_url: str
    description: str | None = None
    topics: Sequence[str] = ()
    published_at: datetime | None = None


@dataclass
class RecordIn:
    source: str
    external_id: str
    source_url: str
    metadata: dict[str, Any]
    metrics: dict[str, int]


def upsert(session: Session, doc: DocumentIn, rec: RecordIn, seen_at: datetime) -> int:
    # ponytail: one record per call; batch if a 5,000-repo refresh measures slow.
    topics = list(
        dict.fromkeys(tag for topic in doc.topics if (tag := topic.strip().lower()))
    )
    document_stmt = insert(Document).values(
        canonical_key=doc.canonical_key,
        type=doc.type,
        title=doc.title,
        canonical_url=doc.canonical_url,
        description=doc.description,
        topics=topics,
        published_at=doc.published_at,
        updated_at=seen_at,
    )
    incoming = document_stmt.excluded
    merged: dict[str, Any]
    if rec.source == HOME_SOURCE.get(doc.type):
        merged = {
            name: incoming[name]
            for name in (
                "type",
                "title",
                "description",
                "canonical_url",
                "topics",
                "published_at",
            )
        }
    else:
        merged = {
            "description": func.coalesce(Document.description, incoming.description),
            "published_at": func.coalesce(Document.published_at, incoming.published_at),
            "topics": case(
                (func.cardinality(Document.topics) == 0, incoming.topics),
                else_=Document.topics,
            ),
        }
    changed = or_(
        *(
            getattr(Document, name).is_distinct_from(value)
            for name, value in merged.items()
        )
    )
    document_id = session.execute(
        document_stmt.on_conflict_do_update(
            index_elements=[Document.canonical_key],
            set_={
                **merged,
                "updated_at": case((changed, seen_at), else_=Document.updated_at),
            },
        ).returning(Document.id)
    ).scalar_one()

    # The ORM maps metadata as meta; the conflict update uses the column name.
    record_stmt = insert(SourceRecord).values(
        document_id=document_id,
        source=rec.source,
        external_id=rec.external_id,
        source_url=rec.source_url,
        meta=rec.metadata,
        metrics=rec.metrics,
        first_seen_at=seen_at,
        last_seen_at=seen_at,
    )
    incoming_record = record_stmt.excluded
    record_id, old_metrics = session.execute(
        record_stmt.on_conflict_do_update(
            index_elements=[SourceRecord.source, SourceRecord.external_id],
            set_={
                "document_id": incoming_record.document_id,
                "source_url": incoming_record.source_url,
                "metadata": incoming_record["metadata"],
                "metrics": SourceRecord.metrics.op("||")(incoming_record.metrics),
                "last_seen_at": incoming_record.last_seen_at,
            },
        ).returning(SourceRecord.id, literal_column("old.metrics").label("old_metrics"))
    ).one()

    snapshots = [
        {
            "source_record_id": record_id,
            "metric_name": name,
            "collected_at": seen_at,
            "value": value,
        }
        for name, value in rec.metrics.items()
        if old_metrics is None or name not in old_metrics or old_metrics[name] != value
    ]
    if snapshots:
        session.execute(
            insert(MetricSnapshot).values(snapshots).on_conflict_do_nothing()
        )
    return record_id
