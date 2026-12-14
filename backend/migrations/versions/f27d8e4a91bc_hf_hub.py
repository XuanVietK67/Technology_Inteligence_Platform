"""HF Hub models, datasets, citations, and trending likes.

Revision ID: f27d8e4a91bc
Revises: c9a6f2810d42
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f27d8e4a91bc"
down_revision: str | Sequence[str] | None = "c9a6f2810d42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


OLD_TRENDING_SQL = r"""
CREATE MATERIALIZED VIEW trending_scores AS
WITH windows(period, span) AS (
    VALUES ('24h'::text, interval '24 hours'), ('7d', interval '7 days')
), primary_metric(source, metric) AS (
    VALUES ('github'::text, 'stars'::text),
           ('hackernews', 'points'), ('hf_daily_papers', 'upvotes')
), records AS (
    SELECT r.id, r.document_id, r.source, m.metric,
           CASE WHEN jsonb_typeof(r.metrics -> m.metric) = 'number'
                THEN (r.metrics ->> m.metric)::numeric END AS current_value,
           CASE r.source
               WHEN 'github' THEN r.metadata ->> 'created_at'
               WHEN 'hf_daily_papers'
                   THEN r.metadata -> 'paper' ->> 'submittedOnDailyAt'
           END AS posted_iso,
           CASE WHEN r.source = 'hackernews'
                     AND jsonb_typeof(r.metadata -> 'time') = 'number'
                THEN (r.metadata ->> 'time')::numeric END AS posted_epoch
    FROM source_records r
    JOIN primary_metric m ON m.source = r.source
), dated AS (
    SELECT *, CASE
        WHEN posted_iso ~ '^\d{4}-\d\d-\d\d'
             AND pg_input_is_valid(posted_iso, 'timestamp with time zone')
            THEN posted_iso::timestamptz
        -- Keep numeric source data within Postgres' timestamp range.
        WHEN posted_epoch BETWEEN -210866803200 AND 9224318015999
            THEN to_timestamp(posted_epoch::double precision)
    END AS posted_at
    FROM records
    WHERE current_value IS NOT NULL
), deltas AS (
    SELECT w.period, r.id, r.document_id, r.source, r.metric,
           r.current_value - CASE
               WHEN r.posted_at > now() - w.span THEN 0
               ELSE coalesce(
                   (SELECT s.value FROM metric_snapshots s
                    WHERE s.source_record_id = r.id
                      AND s.metric_name = r.metric
                      AND s.collected_at <= now() - w.span
                    ORDER BY s.collected_at DESC LIMIT 1),
                   (SELECT s.value FROM metric_snapshots s
                    WHERE s.source_record_id = r.id
                      AND s.metric_name = r.metric
                    ORDER BY s.collected_at LIMIT 1),
                   r.current_value
               )
           END AS delta
    FROM dated r CROSS JOIN windows w
), percentiles AS (
    SELECT *, cume_dist() OVER (
        PARTITION BY period, source ORDER BY delta
    ) AS percentile
    FROM deltas
    WHERE delta > 0
), best AS (
    SELECT DISTINCT ON (period, document_id, source) *
    FROM percentiles
    ORDER BY period, document_id, source, percentile DESC, id
)
SELECT period, document_id, sum(percentile)::double precision AS score,
       jsonb_agg(jsonb_build_object(
           'source', source, 'metric', metric,
           'delta', delta, 'percentile', percentile
       ) ORDER BY source) AS signals
FROM best
GROUP BY period, document_id
WITH DATA
"""

NEW_TRENDING_SQL = r"""
CREATE MATERIALIZED VIEW trending_scores AS
WITH windows(period, span) AS (
    VALUES ('24h'::text, interval '24 hours'), ('7d', interval '7 days')
), primary_metric(source, metric) AS (
    VALUES ('github'::text, 'stars'::text),
           ('hackernews', 'points'), ('hf_daily_papers', 'upvotes'),
           ('hf_hub', 'likes')
), records AS (
    SELECT r.id, r.document_id, r.source, m.metric,
           CASE WHEN jsonb_typeof(r.metrics -> m.metric) = 'number'
                THEN (r.metrics ->> m.metric)::numeric END AS current_value,
           CASE r.source
               WHEN 'github' THEN r.metadata ->> 'created_at'
               WHEN 'hf_hub' THEN r.metadata ->> 'createdAt'
               WHEN 'hf_daily_papers'
                   THEN r.metadata -> 'paper' ->> 'submittedOnDailyAt'
           END AS posted_iso,
           CASE WHEN r.source = 'hackernews'
                     AND jsonb_typeof(r.metadata -> 'time') = 'number'
                THEN (r.metadata ->> 'time')::numeric END AS posted_epoch
    FROM source_records r
    JOIN primary_metric m ON m.source = r.source
), dated AS (
    SELECT *, CASE
        WHEN posted_iso ~ '^\d{4}-\d\d-\d\d'
             AND pg_input_is_valid(posted_iso, 'timestamp with time zone')
            THEN posted_iso::timestamptz
        -- Keep numeric source data within Postgres' timestamp range.
        WHEN posted_epoch BETWEEN -210866803200 AND 9224318015999
            THEN to_timestamp(posted_epoch::double precision)
    END AS posted_at
    FROM records
    WHERE current_value IS NOT NULL
), deltas AS (
    SELECT w.period, r.id, r.document_id, r.source, r.metric,
           r.current_value - CASE
               WHEN r.posted_at > now() - w.span THEN 0
               ELSE coalesce(
                   (SELECT s.value FROM metric_snapshots s
                    WHERE s.source_record_id = r.id
                      AND s.metric_name = r.metric
                      AND s.collected_at <= now() - w.span
                    ORDER BY s.collected_at DESC LIMIT 1),
                   (SELECT s.value FROM metric_snapshots s
                    WHERE s.source_record_id = r.id
                      AND s.metric_name = r.metric
                    ORDER BY s.collected_at LIMIT 1),
                   r.current_value
               )
           END AS delta
    FROM dated r CROSS JOIN windows w
), percentiles AS (
    SELECT *, cume_dist() OVER (
        PARTITION BY period, source ORDER BY delta
    ) AS percentile
    FROM deltas
    WHERE delta > 0
), best AS (
    SELECT DISTINCT ON (period, document_id, source) *
    FROM percentiles
    ORDER BY period, document_id, source, percentile DESC, id
)
SELECT period, document_id, sum(percentile)::double precision AS score,
       jsonb_agg(jsonb_build_object(
           'source', source, 'metric', metric,
           'delta', delta, 'percentile', percentile
       ) ORDER BY source) AS signals
FROM best
GROUP BY period, document_id
WITH DATA
"""


def _checks(*, hf_hub: bool) -> None:
    for name, table, condition in (
        (
            "ck_documents_type",
            "documents",
            "type IN ('repo', 'paper', 'story', 'link', 'model', 'dataset')"
            if hf_hub
            else "type IN ('repo', 'paper', 'story', 'link')",
        ),
        (
            "ck_source_records_source",
            "source_records",
            "source IN ('github', 'hackernews', 'hf_daily_papers', 'arxiv', 'hf_hub')"
            if hf_hub
            else "source IN ('github', 'hackernews', 'hf_daily_papers', 'arxiv')",
        ),
        (
            "ck_document_relations_type",
            "document_relations",
            "relation_type IN ('has_code', 'cites')"
            if hf_hub
            else "relation_type IN ('has_code')",
        ),
    ):
        op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(name, table, condition)


def _create_view(sql: str) -> None:
    op.execute(sql)
    op.execute(
        "CREATE UNIQUE INDEX ix_trending_scores_period_document_id "
        "ON trending_scores (period, document_id)"
    )


def upgrade() -> None:
    _checks(hf_hub=True)
    op.execute("DROP MATERIALIZED VIEW trending_scores")
    _create_view(NEW_TRENDING_SQL)


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW trending_scores")
    _checks(hf_hub=False)
    _create_view(OLD_TRENDING_SQL)
