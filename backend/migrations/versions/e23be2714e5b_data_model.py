"""data model

Revision ID: e23be2714e5b
Revises:
Create Date: 2026-12-12 12:41:31.090273
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e23be2714e5b"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("canonical_key", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("canonical_url", sa.Text(), nullable=False),
        sa.Column(
            "topics",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'::text[]"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed(
                "setweight(to_tsvector('english', title), 'A') || "
                "setweight(to_tsvector('english', coalesce(description, '')), 'B')",
                persisted=True,
            ),
            nullable=False,
        ),
        sa.CheckConstraint(
            "type IN ('repo', 'paper', 'story', 'link')", name="ck_documents_type"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("canonical_key"),
    )
    op.create_index(
        "ix_documents_search_vector",
        "documents",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_index(
        "ix_documents_topics",
        "documents",
        ["topics"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_table(
        "source_records",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("external_id", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tracking_stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "source IN ('github', 'hackernews', 'hf_daily_papers', 'arxiv')",
            name="ck_source_records_source",
        ),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source", "external_id", name="uq_source_records_source_external_id"
        ),
    )
    op.create_index(
        op.f("ix_source_records_document_id"),
        "source_records",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        "ix_source_records_tracking_source",
        "source_records",
        ["source"],
        unique=False,
        postgresql_where=sa.text("tracking_stopped_at IS NULL"),
    )
    op.create_table(
        "document_relations",
        sa.Column("from_document_id", sa.BigInteger(), nullable=False),
        sa.Column("to_document_id", sa.BigInteger(), nullable=False),
        sa.Column("relation_type", sa.Text(), nullable=False),
        sa.Column("confidence", sa.REAL(), nullable=False),
        sa.Column("found_in_record_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "relation_type IN ('has_code')", name="ck_document_relations_type"
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_document_relations_confidence",
        ),
        sa.CheckConstraint(
            "from_document_id <> to_document_id", name="ck_document_relations_distinct"
        ),
        sa.ForeignKeyConstraint(["found_in_record_id"], ["source_records.id"]),
        sa.ForeignKeyConstraint(["from_document_id"], ["documents.id"]),
        sa.ForeignKeyConstraint(["to_document_id"], ["documents.id"]),
        sa.PrimaryKeyConstraint("from_document_id", "to_document_id", "relation_type"),
    )
    op.create_table(
        "metric_snapshots",
        sa.Column("source_record_id", sa.BigInteger(), nullable=False),
        sa.Column("metric_name", sa.Text(), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["source_record_id"], ["source_records.id"]),
        sa.PrimaryKeyConstraint("source_record_id", "metric_name", "collected_at"),
    )


def downgrade() -> None:
    op.drop_table("metric_snapshots")
    op.drop_table("document_relations")
    op.drop_index(
        "ix_source_records_tracking_source",
        table_name="source_records",
        postgresql_where=sa.text("tracking_stopped_at IS NULL"),
    )
    op.drop_index(op.f("ix_source_records_document_id"), table_name="source_records")
    op.drop_table("source_records")
    op.drop_index("ix_documents_topics", table_name="documents", postgresql_using="gin")
    op.drop_index(
        "ix_documents_search_vector", table_name="documents", postgresql_using="gin"
    )
    op.drop_table("documents")
