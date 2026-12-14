"""Document search and detail API contracts."""

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy import case, func, literal, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from techintel import db
from techintel.models import Document, DocumentRelation, SourceRecord

router = APIRouter()


class DocumentSummary(BaseModel):
    id: int
    type: Literal["repo", "paper", "story", "link", "model", "dataset", "article"]
    title: str
    description: str | None
    canonical_url: str
    topics: list[str]
    published_at: datetime | None
    sources: list[
        Literal["github", "hackernews", "hf_daily_papers", "arxiv", "hf_hub", "blog"]
    ]


class DocumentPage(BaseModel):
    items: list[DocumentSummary]
    total: int
    page: int
    page_size: int


class SourceRecordDetail(BaseModel):
    id: int
    source: Literal[
        "github", "hackernews", "hf_daily_papers", "arxiv", "hf_hub", "blog"
    ]
    external_id: str
    source_url: str
    metrics: dict[str, int]
    first_seen_at: datetime
    last_seen_at: datetime


class DocumentRelationDetail(BaseModel):
    relation_type: Literal["has_code", "cites", "mentions"]
    direction: Literal["outgoing", "incoming"]
    confidence: float
    document: DocumentSummary


class DocumentDetail(DocumentSummary):
    records: list[SourceRecordDetail]
    relations: list[DocumentRelationDetail]


def document_sources(
    session: Session, document_ids: Iterable[int]
) -> dict[int, list[str]]:
    """Fetch all distinct sources in the same order for each document on a page."""
    sources: dict[int, list[str]] = {document_id: [] for document_id in document_ids}
    if sources:
        source_rows = session.execute(
            select(SourceRecord.document_id, SourceRecord.source)
            .where(SourceRecord.document_id.in_(sources))
            .distinct()
            .order_by(SourceRecord.source)
        )
        for document_id, document_source in source_rows:
            sources[document_id].append(document_source)
    return sources


@router.get("/documents", response_model=DocumentPage)
def list_documents(
    q: Annotated[str | None, Query(max_length=200)] = None,
    source: Annotated[
        Literal["github", "hackernews", "hf_daily_papers", "arxiv", "hf_hub", "blog"]
        | None,
        Query(),
    ] = None,
    topic: Annotated[str | None, Query(max_length=100)] = None,
    published_from: Annotated[date | None, Query()] = None,
    published_to: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DocumentPage:
    if published_from and published_to and published_from > published_to:
        raise HTTPException(
            status_code=422, detail="published_from must not be after published_to"
        )

    q = q.replace("\x00", "").strip() if q is not None else ""
    topic = topic.replace("\x00", "").strip().lower() if topic is not None else ""
    filters: list[ColumnElement[bool]] = []
    statement = select(
        Document.id,
        Document.type,
        Document.title,
        Document.description,
        Document.canonical_url,
        Document.topics,
        Document.published_at,
    )
    if q:
        query = func.websearch_to_tsquery("english", q)
        filters.append(Document.search_vector.bool_op("@@")(query))
        statement = statement.order_by(
            func.ts_rank(Document.search_vector, query).desc()
        )
    if source:
        filters.append(
            select(SourceRecord.id)
            .where(
                SourceRecord.document_id == Document.id,
                SourceRecord.source == source,
            )
            .exists()
        )
    if topic:
        filters.append(Document.topics.contains([topic]))
    if published_from:
        filters.append(
            Document.published_at >= datetime.combine(published_from, time.min, UTC)
        )
    if published_to:
        # Add the day in Postgres so date.max remains a valid inclusive bound.
        filters.append(
            Document.published_at
            < literal(datetime.combine(published_to, time.min, UTC)) + timedelta(days=1)
        )

    statement = (
        statement.where(*filters)
        .order_by(Document.published_at.desc().nulls_last(), Document.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    with db.SessionLocal() as session:
        total = session.scalar(
            select(func.count()).select_from(Document).where(*filters)
        )
        rows = session.execute(statement).mappings().all()
        sources = document_sources(session, (row.id for row in rows))

        return DocumentPage(
            items=[
                DocumentSummary.model_validate({**row, "sources": sources[row.id]})
                for row in rows
            ],
            total=total or 0,
            page=page,
            page_size=page_size,
        )


@router.get("/documents/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
) -> DocumentDetail:
    document_columns = (
        Document.id,
        Document.type,
        Document.title,
        Document.description,
        Document.canonical_url,
        Document.topics,
        Document.published_at,
    )
    outgoing = DocumentRelation.from_document_id == document_id
    related_id = case(
        (outgoing, DocumentRelation.to_document_id),
        else_=DocumentRelation.from_document_id,
    )
    with db.SessionLocal() as session:
        document = (
            session.execute(select(*document_columns).where(Document.id == document_id))
            .mappings()
            .one_or_none()
        )
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found")

        records = session.execute(
            select(
                SourceRecord.id,
                SourceRecord.source,
                SourceRecord.external_id,
                SourceRecord.source_url,
                SourceRecord.metrics,
                SourceRecord.first_seen_at,
                SourceRecord.last_seen_at,
            )
            .where(SourceRecord.document_id == document_id)
            .order_by(SourceRecord.source, SourceRecord.id)
        ).mappings()
        relations = (
            session.execute(
                select(
                    *document_columns,
                    DocumentRelation.relation_type,
                    DocumentRelation.confidence,
                    case((outgoing, "outgoing"), else_="incoming").label("direction"),
                )
                .select_from(DocumentRelation)
                .join(Document, Document.id == related_id)
                .where(outgoing | (DocumentRelation.to_document_id == document_id))
                .order_by(
                    DocumentRelation.relation_type,
                    Document.id,
                    case((outgoing, 0), else_=1),
                )
            )
            .mappings()
            .all()
        )
        sources = document_sources(
            session, {document_id, *(row.id for row in relations)}
        )
        return DocumentDetail.model_validate(
            {
                **document,
                "sources": sources[document_id],
                "records": [SourceRecordDetail.model_validate(row) for row in records],
                "relations": [
                    {
                        "relation_type": row.relation_type,
                        "direction": row.direction,
                        "confidence": row.confidence,
                        "document": {**row, "sources": sources[row.id]},
                    }
                    for row in relations
                ],
            }
        )
