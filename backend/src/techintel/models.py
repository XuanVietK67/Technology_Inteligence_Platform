"""Application tables shared by collectors, queries, and migrations."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    REAL,
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from techintel.db import Base


class Checkpoint(Base):
    __tablename__ = "checkpoints"

    source: Mapped[str] = mapped_column(Text, primary_key=True)
    scope: Mapped[str] = mapped_column(Text, primary_key=True)
    cursor: Mapped[str | None] = mapped_column(Text)
    last_success_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "type IN ('repo', 'paper', 'story', 'link', 'model', 'dataset', 'article')",
            name="ck_documents_type",
        ),
        Index("ix_documents_topics", "topics", postgresql_using="gin"),
        Index("ix_documents_search_vector", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    canonical_key: Mapped[str] = mapped_column(Text, unique=True)
    type: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    canonical_url: Mapped[str] = mapped_column(Text)
    topics: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'::text[]")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', title), 'A') || "
            "setweight(to_tsvector('english', coalesce(description, '')), 'B')",
            persisted=True,
        ),
    )


class SourceRecord(Base):
    __tablename__ = "source_records"
    __table_args__ = (
        CheckConstraint(
            "source IN ('github', 'hackernews', 'hf_daily_papers', "
            "'arxiv', 'hf_hub', 'blog')",
            name="ck_source_records_source",
        ),
        UniqueConstraint(
            "source", "external_id", name="uq_source_records_source_external_id"
        ),
        Index(
            "ix_source_records_tracking_source",
            "source",
            postgresql_where=text("tracking_stopped_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    source: Mapped[str] = mapped_column(Text)
    external_id: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB)
    metrics: Mapped[dict[str, int]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    tracking_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    tracking_stopped_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshots"

    source_record_id: Mapped[int] = mapped_column(
        ForeignKey("source_records.id"), primary_key=True
    )
    metric_name: Mapped[str] = mapped_column(Text, primary_key=True)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True
    )
    value: Mapped[int] = mapped_column(BigInteger)


class DocumentRelation(Base):
    __tablename__ = "document_relations"
    __table_args__ = (
        CheckConstraint(
            "relation_type IN ('has_code', 'cites', 'mentions')",
            name="ck_document_relations_type",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_document_relations_confidence",
        ),
        CheckConstraint(
            "from_document_id <> to_document_id", name="ck_document_relations_distinct"
        ),
    )

    from_document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"), primary_key=True
    )
    to_document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"), primary_key=True
    )
    relation_type: Mapped[str] = mapped_column(Text, primary_key=True)
    confidence: Mapped[float] = mapped_column(REAL)
    found_in_record_id: Mapped[int | None] = mapped_column(
        ForeignKey("source_records.id")
    )
