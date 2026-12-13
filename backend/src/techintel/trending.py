"""Refresh the materialized trending scores after collection completes."""

from sqlalchemy import text

from techintel import db


def refresh() -> None:
    with db.SessionLocal() as session:
        session.execute(text("REFRESH MATERIALIZED VIEW CONCURRENTLY trending_scores"))
        session.commit()
