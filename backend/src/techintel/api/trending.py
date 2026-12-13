"""Rank documents using the most recently refreshed trending scores."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Double, Text, column, func, select, table
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql.elements import ColumnElement

from techintel import db
from techintel.api.documents import DocumentSummary, document_sources
from techintel.models import Document

router = APIRouter()

trending_scores = table(
    "trending_scores",
    column("period", Text),
    column("document_id", BigInteger),
    column("score", Double),
    column("signals", JSONB),
)


class TrendingSignal(BaseModel):
    source: Literal["github", "hackernews", "hf_daily_papers", "hf_hub"]
    metric: Literal["stars", "points", "upvotes", "likes"]
    delta: int = Field(ge=1)
    percentile: float = Field(gt=0, le=1)


class TrendingItem(DocumentSummary):
    score: float
    signals: list[TrendingSignal]


class TrendingPage(BaseModel):
    window: Literal["24h", "7d"]
    items: list[TrendingItem]
    total: int
    page: int
    page_size: int


@router.get("/trending", response_model=TrendingPage)
def list_trending(
    window: Annotated[Literal["24h", "7d"], Query()] = "24h",
    source: Annotated[
        Literal["github", "hackernews", "hf_daily_papers", "hf_hub"] | None, Query()
    ] = None,
    topic: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> TrendingPage:
    topic = topic.replace("\x00", "").strip().lower() if topic is not None else ""
    filters: list[ColumnElement[bool]] = [trending_scores.c.period == window]
    if source:
        filters.append(trending_scores.c.signals.contains([{"source": source}]))
    if topic:
        filters.append(Document.topics.contains([topic]))

    joined = trending_scores.join(
        Document, Document.id == trending_scores.c.document_id
    )
    statement = (
        select(
            Document.id,
            Document.type,
            Document.title,
            Document.description,
            Document.canonical_url,
            Document.topics,
            Document.published_at,
            trending_scores.c.score,
            trending_scores.c.signals,
        )
        .select_from(joined)
        .where(*filters)
        .order_by(trending_scores.c.score.desc(), Document.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    with db.SessionLocal() as session:
        total = session.scalar(select(func.count()).select_from(joined).where(*filters))
        rows = session.execute(statement).mappings().all()
        sources = document_sources(session, (row.id for row in rows))
        return TrendingPage(
            window=window,
            items=[
                TrendingItem.model_validate({**row, "sources": sources[row.id]})
                for row in rows
            ],
            total=total or 0,
            page=page,
            page_size=page_size,
        )
