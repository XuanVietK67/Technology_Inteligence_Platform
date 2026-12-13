"""GET /documents/{id}: records with latest metrics and relations (rules D1-D4)."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select, update

from techintel import db
from techintel.api.main import app
from techintel.models import Document, DocumentRelation, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
T1 = T0 + timedelta(hours=6)
PAPER = "arxiv:2401.00001"
REPO = "github:1001"
RECORD_KEYS = {
    "id",
    "source",
    "external_id",
    "source_url",
    "metrics",
    "first_seen_at",
    "last_seen_at",
}


def _record(
    key: str,
    source: str,
    external_id: str,
    *,
    type_: str = "paper",
    title: str = "Doc",
    metrics: dict[str, int] | None = None,
    seen_at: datetime = T0,
    description: str | None = None,
    topics: Sequence[str] = (),
    published_at: datetime | None = None,
) -> int:
    """Upsert one source record onto the document `key`; return the record id."""
    with db.SessionLocal() as session:
        record_id = upsert(
            session,
            DocumentIn(
                canonical_key=key,
                type=type_,
                title=title,
                canonical_url=f"https://example.com/{key}",
                description=description,
                topics=topics,
                published_at=published_at,
            ),
            RecordIn(
                source=source,
                external_id=external_id,
                source_url=f"https://{source}.example/{external_id}",
                metadata={"raw": "payload"},
                metrics=metrics or {},
            ),
            seen_at,
        )
        session.commit()
    return record_id


def _doc_id(key: str) -> int:
    with db.SessionLocal() as session:
        doc_id = session.scalar(
            select(Document.id).where(Document.canonical_key == key)
        )
    assert doc_id is not None
    return doc_id


def _bare_document(key: str, title: str = "Bare") -> int:
    """A document with no source record at all."""
    with db.SessionLocal() as session:
        doc_id = session.execute(
            insert(Document)
            .values(
                canonical_key=key,
                type="repo",
                title=title,
                canonical_url=f"https://example.com/{key}",
                topics=[],
                updated_at=T0,
            )
            .returning(Document.id)
        ).scalar_one()
        session.commit()
    return doc_id


def _relate(from_id: int, to_id: int, confidence: float = 0.5) -> None:
    with db.SessionLocal() as session:
        session.execute(
            insert(DocumentRelation).values(
                from_document_id=from_id,
                to_document_id=to_id,
                relation_type="has_code",
                confidence=confidence,
            )
        )
        session.commit()


def _get(path: str) -> Any:
    with TestClient(app) as client:
        return client.get(path)


def _detail(doc_id: int) -> dict[str, Any]:
    response = _get(f"/documents/{doc_id}")
    assert response.status_code == 200, response.text
    return response.json()


def _seed_paper_with_repo() -> tuple[int, int]:
    """Issue done-when case: a paper with HF, arXiv and an HN story, plus a repo."""
    _record(PAPER, "hf_daily_papers", "2401.00001", metrics={"upvotes": 10})
    _record(PAPER, "arxiv", "2401.00001", title="Attention Paper")
    _record(PAPER, "hackernews", "9001", type_="story", metrics={"points": 50})
    _record(REPO, "github", "1001", type_="repo", metrics={"stars": 100})
    paper_id, repo_id = _doc_id(PAPER), _doc_id(REPO)
    _relate(paper_id, repo_id)
    return paper_id, repo_id


def test_done_when_paper_with_repo_and_hn_story_shows_all_sources() -> None:
    paper_id, repo_id = _seed_paper_with_repo()

    paper = _detail(paper_id)

    assert paper["id"] == paper_id
    assert paper["title"] == "Attention Paper"
    assert paper["sources"] == ["arxiv", "hackernews", "hf_daily_papers"]
    assert [(r["source"], r["metrics"]) for r in paper["records"]] == [
        ("arxiv", {}),
        ("hackernews", {"points": 50}),
        ("hf_daily_papers", {"upvotes": 10}),
    ]
    assert len(paper["relations"]) == 1
    relation = paper["relations"][0]
    assert relation["relation_type"] == "has_code"
    assert relation["direction"] == "outgoing"
    assert relation["document"]["id"] == repo_id
    assert relation["document"]["type"] == "repo"
    assert relation["document"]["sources"] == ["github"]

    repo = _detail(repo_id)

    assert repo["sources"] == ["github"]
    assert [(r["source"], r["metrics"]) for r in repo["records"]] == [
        ("github", {"stars": 100})
    ]
    assert [
        (r["relation_type"], r["direction"], r["document"]["id"])
        for r in repo["relations"]
    ] == [("has_code", "incoming", paper_id)]
    assert repo["relations"][0]["document"]["sources"] == [
        "arxiv",
        "hackernews",
        "hf_daily_papers",
    ]


def test_done_when_hn_story_on_repo_shows_in_related_sources() -> None:
    _record(PAPER, "arxiv", "2401.00001")
    _record(REPO, "github", "1001", type_="repo")
    _record(REPO, "hackernews", "9002", type_="story")
    paper_id, repo_id = _doc_id(PAPER), _doc_id(REPO)
    _relate(paper_id, repo_id)

    relations = _detail(paper_id)["relations"]

    assert [r["document"]["id"] for r in relations] == [repo_id]
    assert relations[0]["document"]["sources"] == ["github", "hackernews"]


def test_d1_unknown_document_is_404() -> None:
    for path in ("/documents/999999999", "/documents/9223372036854775807"):
        response = _get(path)
        assert response.status_code == 404, path
        assert response.json() == {"detail": "Document not found"}


@pytest.mark.parametrize("raw_id", ["0", "-1", "abc", "1.5", "9223372036854775808"])
def test_d1_invalid_id_is_422(raw_id: str) -> None:
    assert _get(f"/documents/{raw_id}").status_code == 422


def test_d1_document_list_unchanged() -> None:
    paper_id, repo_id = _seed_paper_with_repo()

    response = _get("/documents")

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"items", "total", "page", "page_size"}
    assert {item["id"] for item in body["items"]} == {paper_id, repo_id}
    assert all("records" not in item for item in body["items"])


def test_d2_summary_fields_match_document() -> None:
    _record(
        PAPER,
        "arxiv",
        "2401.00001",
        title="Detail Paper",
        description="A paper about retrieval.",
        topics=("LLM", "Retrieval"),
        published_at=T0,
    )
    _record(PAPER, "hf_daily_papers", "2401.00001")
    paper_id = _doc_id(PAPER)

    body = _detail(paper_id)

    assert {key: body[key] for key in body if key not in ("records", "relations")} == {
        "id": paper_id,
        "type": "paper",
        "title": "Detail Paper",
        "description": "A paper about retrieval.",
        "canonical_url": f"https://example.com/{PAPER}",
        "topics": ["llm", "retrieval"],
        "published_at": body["published_at"],
        "sources": ["arxiv", "hf_daily_papers"],
    }
    assert datetime.fromisoformat(body["published_at"]) == T0


def test_d2_published_at_null() -> None:
    _record(REPO, "github", "1001", type_="repo")

    body = _detail(_doc_id(REPO))

    assert body["published_at"] is None
    assert body["description"] is None


def test_d3_metrics_are_latest_values_not_first_snapshot() -> None:
    record_id = _record(
        PAPER, "hf_daily_papers", "2401.00001", metrics={"upvotes": 10, "comments": 1}
    )
    _record(
        PAPER,
        "hf_daily_papers",
        "2401.00001",
        metrics={"upvotes": 25, "comments": 3},
        seen_at=T1,
    )

    (record,) = _detail(_doc_id(PAPER))["records"]

    assert record["id"] == record_id
    assert record["metrics"] == {"upvotes": 25, "comments": 3}
    assert datetime.fromisoformat(record["first_seen_at"]) == T0
    assert datetime.fromisoformat(record["last_seen_at"]) == T1


def test_d3_record_fields_without_metadata() -> None:
    record_id = _record(REPO, "github", "1001", type_="repo", metrics={"stars": 7})

    (record,) = _detail(_doc_id(REPO))["records"]

    assert set(record) == RECORD_KEYS
    assert record == {
        "id": record_id,
        "source": "github",
        "external_id": "1001",
        "source_url": "https://github.example/1001",
        "metrics": {"stars": 7},
        "first_seen_at": record["first_seen_at"],
        "last_seen_at": record["last_seen_at"],
    }


def test_d3_stopped_record_is_still_listed() -> None:
    record_id = _record(REPO, "github", "1001", type_="repo", metrics={"stars": 7})
    with db.SessionLocal() as session:
        session.execute(
            update(SourceRecord)
            .where(SourceRecord.id == record_id)
            .values(tracking_stopped_at=T1)
        )
        session.commit()

    records = _detail(_doc_id(REPO))["records"]

    assert [r["id"] for r in records] == [record_id]
    assert records[0]["metrics"] == {"stars": 7}


def test_d3_records_sorted_by_source_then_id() -> None:
    hn_late_external = _record(PAPER, "hackernews", "200", type_="story")
    hn_early_external = _record(PAPER, "hackernews", "100", type_="story")
    arxiv = _record(PAPER, "arxiv", "2401.00001")
    hf = _record(PAPER, "hf_daily_papers", "2401.00001")

    records = _detail(_doc_id(PAPER))["records"]

    assert hn_late_external < hn_early_external
    assert [(r["source"], r["id"]) for r in records] == [
        ("arxiv", arxiv),
        ("hackernews", hn_late_external),
        ("hackernews", hn_early_external),
        ("hf_daily_papers", hf),
    ]
    assert [r["external_id"] for r in records[1:3]] == ["200", "100"]


def test_d4_no_relations_is_empty_list() -> None:
    _record(PAPER, "arxiv", "2401.00001")

    assert _detail(_doc_id(PAPER))["relations"] == []


def test_d4_relations_sorted_by_related_document_id() -> None:
    _record(PAPER, "arxiv", "2401.00001")
    _record("github:1", "github", "1", type_="repo", title="First repo")
    _record("github:2", "github", "2", type_="repo", title="Second repo")
    paper_id = _doc_id(PAPER)
    first, second = _doc_id("github:1"), _doc_id("github:2")
    _relate(paper_id, second)
    _relate(paper_id, first)

    relations = _detail(paper_id)["relations"]

    assert first < second
    assert [(r["document"]["id"], r["document"]["title"]) for r in relations] == [
        (first, "First repo"),
        (second, "Second repo"),
    ]
    assert {r["direction"] for r in relations} == {"outgoing"}


def test_d4_two_way_pair_lists_outgoing_before_incoming() -> None:
    _record(PAPER, "arxiv", "2401.00001")
    _record(REPO, "github", "1001", type_="repo")
    paper_id, repo_id = _doc_id(PAPER), _doc_id(REPO)
    _relate(repo_id, paper_id, confidence=0.25)
    _relate(paper_id, repo_id, confidence=0.5)

    paper_relations = _detail(paper_id)["relations"]
    repo_relations = _detail(repo_id)["relations"]

    assert [
        (r["direction"], r["confidence"], r["document"]["id"]) for r in paper_relations
    ] == [("outgoing", 0.5, repo_id), ("incoming", 0.25, repo_id)]
    assert [
        (r["direction"], r["confidence"], r["document"]["id"]) for r in repo_relations
    ] == [("outgoing", 0.25, paper_id), ("incoming", 0.5, paper_id)]


def test_d4_related_document_summary_and_empty_sources() -> None:
    _record(PAPER, "arxiv", "2401.00001")
    paper_id = _doc_id(PAPER)
    bare_id = _bare_document("github:404", title="Recordless repo")
    _relate(paper_id, bare_id, confidence=0.25)

    (relation,) = _detail(paper_id)["relations"]

    assert relation == {
        "relation_type": "has_code",
        "direction": "outgoing",
        "confidence": 0.25,
        "document": {
            "id": bare_id,
            "type": "repo",
            "title": "Recordless repo",
            "description": None,
            "canonical_url": "https://example.com/github:404",
            "topics": [],
            "published_at": None,
            "sources": [],
        },
    }
