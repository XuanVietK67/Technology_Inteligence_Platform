"""GET /documents: filters, keyword search, ordering and pagination on real Postgres."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from techintel import db
from techintel.api.main import app
from techintel.models import Document
from techintel.store import DocumentIn, RecordIn, upsert

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _seed(
    key: str,
    *,
    title: str = "Doc",
    type_: str = "repo",
    description: str | None = None,
    topics: Sequence[str] = (),
    published_at: datetime | None = None,
    sources: Sequence[str] = ("github",),
) -> int:
    url = f"https://example.com/{key}"
    with db.SessionLocal() as session:
        for source in sources:
            upsert(
                session,
                DocumentIn(
                    canonical_key=key,
                    type=type_,
                    title=title,
                    canonical_url=url,
                    description=description,
                    topics=topics,
                    published_at=published_at,
                ),
                RecordIn(
                    source=source,
                    external_id=key,
                    source_url=url,
                    metadata={},
                    metrics={},
                ),
                T0,
            )
        doc_id = session.scalar(
            select(Document.id).where(Document.canonical_key == key)
        )
        session.commit()
    assert doc_id is not None
    return doc_id


def _get(**params: Any) -> Any:
    with TestClient(app) as client:
        return client.get("/documents", params=params)


def _ok(**params: Any) -> dict[str, Any]:
    response = _get(**params)
    assert response.status_code == 200, response.text
    return response.json()


def _ids(**params: Any) -> list[int]:
    return [item["id"] for item in _ok(**params)["items"]]


def test_list_shape_and_defaults() -> None:
    doc_id = _seed(
        "github:1",
        title="Hello",
        description="A repo",
        topics=["LLM"],
        published_at=T0,
    )

    body = _ok()

    assert set(body) == {"items", "total", "page", "page_size"}
    assert (body["total"], body["page"], body["page_size"]) == (1, 1, 20)
    [item] = body["items"]
    published_at = item.pop("published_at")
    assert datetime.fromisoformat(published_at) == T0
    assert item == {
        "id": doc_id,
        "type": "repo",
        "title": "Hello",
        "description": "A repo",
        "canonical_url": "https://example.com/github:1",
        "topics": ["llm"],
        "sources": ["github"],
    }


def test_default_order_published_desc_nulls_last() -> None:
    a = _seed("github:a", published_at=T0)
    b = _seed("github:b", published_at=T0 + timedelta(days=1))
    c = _seed("github:c", published_at=None)
    d = _seed("github:d", published_at=T0 + timedelta(days=1))

    assert _ids() == [d, b, a, c]


def test_filter_source() -> None:
    both = _seed("github:both", sources=("hackernews", "github"), published_at=T0)
    gh = _seed("github:only", published_at=T0 - timedelta(days=1))
    hn = _seed(
        "hn:only",
        type_="story",
        sources=("hackernews",),
        published_at=T0 - timedelta(days=2),
    )

    assert _ids(source="github") == [both, gh]
    assert _ids(source="hackernews") == [both, hn]
    assert _ids(source="arxiv") == []
    first = _ok(source="hackernews")["items"][0]
    assert first["sources"] == ["github", "hackernews"]


def test_invalid_source_422() -> None:
    assert _get(source="foo").status_code == 422


def test_filter_topic_normalized() -> None:
    llm = _seed("github:llm", topics=["LLM", "agents"])
    _seed("github:ops", topics=["llm-ops"])

    assert _ids(topic=" LLM ") == [llm]
    assert _ids(topic="llm\x00") == [llm]
    assert _ids(topic="ll") == []


def test_published_range_inclusive_utc() -> None:
    _seed("github:before", published_at=datetime(2025, 12, 31, 23, 59, 59, tzinfo=UTC))
    start = _seed("github:start", published_at=datetime(2026, 1, 1, tzinfo=UTC))
    end = _seed("github:end", published_at=datetime(2026, 1, 2, 23, 59, tzinfo=UTC))
    plus2 = timezone(timedelta(hours=2))
    offset = _seed(
        "github:offset", published_at=datetime(2026, 1, 3, 1, 0, tzinfo=plus2)
    )
    after = _seed("github:after", published_at=datetime(2026, 1, 3, tzinfo=UTC))
    _seed("github:null", published_at=None)

    in_range = _ids(published_from="2026-01-01", published_to="2026-01-02")
    assert sorted(in_range) == sorted([start, end, offset])
    assert sorted(_ids(published_from="2026-01-02")) == sorted([end, offset, after])
    assert _ids(published_to="2025-12-30") == []


def test_published_from_after_to_422() -> None:
    response = _get(published_from="2026-01-02", published_to="2026-01-01")
    assert response.status_code == 422
    assert (
        _get(published_from="2026-01-01", published_to="2026-01-01").status_code == 200
    )


def test_keyword_title_ranks_above_description() -> None:
    in_title = _seed(
        "github:title", title="Agent framework", description="tools", published_at=T0
    )
    in_description = _seed(
        "github:desc",
        title="Toolkit",
        description="Build an agent quickly",
        published_at=T0 + timedelta(days=1),
    )
    _seed("github:none", title="Unrelated", description="nothing here")

    body = _ok(q="agents")

    assert [item["id"] for item in body["items"]] == [in_title, in_description]
    assert body["total"] == 2


@pytest.mark.parametrize(
    ("q", "total"),
    [('"foo" -bar or (', 0), ("the", 0), ("!!!", 0), ("agent\x00", 1)],
)
def test_keyword_websearch_syntax_is_safe(q: str, total: int) -> None:
    _seed("github:agent", title="Agent framework")

    assert _ok(q=q)["total"] == total


def test_blank_q_and_topic_ignored() -> None:
    _seed("github:1", topics=["llm"])
    _seed("github:2")

    assert _ok(q="   ", topic="")["total"] == 2


def test_filters_combine_with_and() -> None:
    day = datetime(2026, 1, 5, tzinfo=UTC)
    match = _seed("github:match", title="Agent", topics=["llm"], published_at=day)
    _seed(
        "github:old",
        title="Agent",
        topics=["llm"],
        published_at=T0 - timedelta(days=200),
    )
    _seed(
        "hn:story",
        type_="story",
        title="Agent",
        topics=["llm"],
        published_at=day,
        sources=("hackernews",),
    )
    _seed("github:web", title="Agent", topics=["web"], published_at=day)
    _seed("github:other", title="Other", topics=["llm"], published_at=day)

    body = _ok(
        q="agent",
        source="github",
        topic="llm",
        published_from="2026-01-01",
        published_to="2026-01-31",
    )

    assert [item["id"] for item in body["items"]] == [match]
    assert body["total"] == 1


def test_pagination_total_and_out_of_range_page() -> None:
    ids = [_seed(f"github:{n}", published_at=T0 + timedelta(days=n)) for n in range(5)]
    newest_first = ids[::-1]

    pages = [_ok(page=page, page_size=2) for page in (1, 2, 3)]
    assert [page["total"] for page in pages] == [5, 5, 5]
    assert [item["id"] for page in pages for item in page["items"]] == newest_first
    assert [len(page["items"]) for page in pages] == [2, 2, 1]

    beyond = _ok(page=4, page_size=2)
    assert beyond["items"] == []
    assert (beyond["total"], beyond["page"], beyond["page_size"]) == (5, 4, 2)


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page": 10001},
        {"page_size": 0},
        {"page_size": 101},
        {"q": "x" * 201},
        {"topic": "x" * 101},
    ],
)
def test_page_and_page_size_bounds_422(params: dict[str, Any]) -> None:
    assert _get(**params).status_code == 422


def test_bounds_at_limits_ok() -> None:
    body = _ok(page=10000, page_size=100, q="x" * 200, topic="x" * 100)
    assert (body["items"], body["total"]) == ([], 0)
