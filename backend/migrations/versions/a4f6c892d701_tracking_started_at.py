"""tracking started at

Revision ID: a4f6c892d701
Revises: e23be2714e5b
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a4f6c892d701"
down_revision: str | Sequence[str] | None = "e23be2714e5b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "source_records",
        sa.Column("tracking_started_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("source_records", "tracking_started_at")
