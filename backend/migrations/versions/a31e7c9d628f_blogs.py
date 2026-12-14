"""Engineering blog articles and mentions.

Revision ID: a31e7c9d628f
Revises: f27d8e4a91bc
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a31e7c9d628f"
down_revision: str | Sequence[str] | None = "f27d8e4a91bc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _checks(*, blogs: bool) -> None:
    for name, table, condition in (
        (
            "ck_documents_type",
            "documents",
            "type IN ('repo', 'paper', 'story', 'link', 'model', 'dataset', 'article')"
            if blogs
            else "type IN ('repo', 'paper', 'story', 'link', 'model', 'dataset')",
        ),
        (
            "ck_source_records_source",
            "source_records",
            "source IN ('github', 'hackernews', 'hf_daily_papers', "
            "'arxiv', 'hf_hub', 'blog')"
            if blogs
            else (
                "source IN ('github', 'hackernews', 'hf_daily_papers', "
                "'arxiv', 'hf_hub')"
            ),
        ),
        (
            "ck_document_relations_type",
            "document_relations",
            "relation_type IN ('has_code', 'cites', 'mentions')"
            if blogs
            else "relation_type IN ('has_code', 'cites')",
        ),
    ):
        op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(name, table, condition)


def upgrade() -> None:
    _checks(blogs=True)


def downgrade() -> None:
    _checks(blogs=False)
