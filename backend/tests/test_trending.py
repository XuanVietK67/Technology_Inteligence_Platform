"""Trending: Δ rules T1–T4, refresh T5 and GET /trending T6 on real Postgres."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest import approx
from sqlalchemy import func, select, update

from techintel import db, flows, trending
from techintel.api.main import app
from techintel.models import Document, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

M = timedelta(minutes=1)
H = timedelta(hours=1)
D = timedelta(days=1)

METRIC = {
    "github": "stars",
    "hackernews": "points",
    "hf_daily_papers": "upvotes",
    "hf_hub": "likes",
}
TYPE = {
    "github": "repo",
    "hackernews": "story",
    "hf_daily_papers": "paper",
    "arxiv": "paper",
    "hf_hub": "model",
}


def _now() -> datetime:
    # Tests run in one transaction, so now() here equals now() at refresh.
    with db.SessionLocal() as session:
        now = session.scalar(select(func.now()))
    assert now is not None
    return now


def _iso(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _posted(source: str, at: datetime) -> dict[str, Any]:
    if source == "github":
        return {"created_at": _iso(at)}
    if source == "hackernews":
        return {"time": int(at.timestamp())}
    if source == "hf_hub":
        return {"createdAt": at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")}
    return {"paper": {"submittedOnDailyAt": _iso(at)}}


def _seed(
    source: str,
    external_id: str,
    history: Sequence[tuple[datetime, int | dict[str, int]]],
    *,
    posted: datetime | None = None,
    metadata: dict[str, Any] | None = None,
    key: str | None = None,
    topics: Sequence[str] = (),
) -> int:
    """Upsert one record at each (seen_at, metrics) so store writes real snapshots."""
    key = key or f"{source}:{external_id}"
    if metadata is None:
        metadata = _posted(source, posted) if posted else {}
    url = f"https://example.com/{key}"
    with db.SessionLocal() as session:
        for seen_at, value in history:
            upsert(
                session,
                DocumentIn(
                    canonical_key=key,
                    type=TYPE[source],
                    title=f"Title {key}",
                    canonical_url=url,
                    topics=topics,
                    published_at=posted,
                ),
                RecordIn(
                    source=source,
                    external_id=external_id,
                    source_url=f"{url}/{source}",
                    metadata=metadata,
                    metrics=value
                    if isinstance(value, dict)
                    else {METRIC[source]: value},
                ),
                seen_at,
            )
        doc_id = session.scalar(
            select(Document.id).where(Document.canonical_key == key)
        )
        session.commit()
    assert doc_id is not None
    return doc_id


def _get(**params: Any) -> Any:
    with TestClient(app) as client:
        return client.get("/trending", params=params)


def _ok(**params: Any) -> dict[str, Any]:
    response = _get(**params)
    assert response.status_code == 200, response.text
    return response.json()


def _ids(**params: Any) -> list[int]:
    return [item["id"] for item in _ok(**params)["items"]]


def _signals(window: str) -> dict[int, dict[str, dict[str, Any]]]:
    body = _ok(window=window, page_size=100)
    assert body["total"] == len(body["items"])
    return {
        item["id"]: {signal["source"]: signal for signal in item["signals"]}
        for item in body["items"]
    }


def _deltas(window: str) -> dict[int, dict[str, int]]:
    return {
        doc_id: {source: signal["delta"] for source, signal in signals.items()}
        for doc_id, signals in _signals(window).items()
    }


def _percentiles(window: str) -> dict[int, dict[str, float]]:
    return {
        doc_id: {source: signal["percentile"] for source, signal in signals.items()}
        for doc_id, signals in _signals(window).items()
    }


# T2 — Δ baselines


def test_t2_published_after_cutoff_counts_from_zero() -> None:
    now = _now()
    story = _seed("hackernews", "1", [(now - H, 30), (now, 50)], posted=now - 2 * H)
    paper = _seed(
        "hf_daily_papers", "2", [(now - 90 * M, 5), (now, 12)], posted=now - 2 * H
    )
    repo = _seed("github", "3", [(now - H, 40), (now, 60)], posted=now - 2 * H)

    trending.refresh()

    expected = {
        story: {"hackernews": 50},
        paper: {"hf_daily_papers": 12},
        repo: {"github": 60},
    }
    assert _deltas("24h") == expected
    assert _deltas("7d") == expected


def test_t2_discovered_after_cutoff_counts_from_first_snapshot() -> None:
    now = _now()
    repo = _seed("github", "1", [(now - 3 * H, 1000), (now, 1100)], posted=now - 30 * D)
    story = _seed(
        "hackernews", "2", [(now - 20 * H, 10), (now, 25)], posted=now - 3 * D
    )
    paper = _seed(
        "hf_daily_papers", "3", [(now - 20 * H, 4), (now, 9)], posted=now - 10 * D
    )

    trending.refresh()

    assert _deltas("24h") == {
        repo: {"github": 100},
        story: {"hackernews": 15},
        paper: {"hf_daily_papers": 5},
    }
    # The story was posted inside the 7-day window: rule (a) wins over (c).
    assert _deltas("7d") == {
        repo: {"github": 100},
        story: {"hackernews": 25},
        paper: {"hf_daily_papers": 5},
    }


def test_t2_latest_snapshot_at_or_before_cutoff_is_the_baseline() -> None:
    now = _now()
    repo = _seed(
        "github",
        "1",
        [(now - 8 * D, 100), (now - 30 * H, 500), (now - 10 * H, 600), (now, 700)],
        posted=now - 60 * D,
    )
    edge = _seed(
        "github",
        "2",
        [(now - 48 * H, 100), (now - 24 * H, 300), (now, 350)],
        posted=now - 60 * D,
    )

    trending.refresh()

    # A snapshot exactly at now - 24h is the 24h baseline (b).
    assert _deltas("24h") == {repo: {"github": 200}, edge: {"github": 50}}
    assert _deltas("7d") == {repo: {"github": 600}, edge: {"github": 250}}


def test_t2_missing_or_invalid_published_at_falls_back_to_snapshots() -> None:
    now = _now()
    history: list[tuple[datetime, int | dict[str, int]]] = [
        (now - 2 * D, 10),
        (now - H, 30),
    ]
    missing = _seed("github", "1", history)
    garbage = _seed("github", "2", history, metadata={"created_at": "garbage"})
    hn_text = _seed("hackernews", "3", history, metadata={"time": "x"})
    hf_number = _seed(
        "hf_daily_papers",
        "4",
        history,
        metadata={"paper": {"submittedOnDailyAt": 20261213}},
    )
    hf_text_paper = _seed("hf_daily_papers", "5", history, metadata={"paper": "x"})
    # Matches the ISO date prefix but is not a real date.
    bad_date = _seed(
        "github", "6", history, metadata={"created_at": "2026-99-99T00:00:00Z"}
    )

    trending.refresh()  # source data never makes the refresh fail

    expected = {
        missing: {"github": 20},
        garbage: {"github": 20},
        bad_date: {"github": 20},
        hn_text: {"hackernews": 20},
        hf_number: {"hf_daily_papers": 20},
        hf_text_paper: {"hf_daily_papers": 20},
    }
    assert _deltas("24h") == expected  # (b)
    assert _deltas("7d") == expected  # (c)


# T1 — primary metric per source


def test_t1_only_the_primary_metric_of_github_hn_and_hf_counts() -> None:
    now = _now()
    old = now - 60 * D
    _seed(
        "hackernews",
        "1",
        [
            (now - 2 * D, {"points": 10, "comments": 1}),
            (now, {"points": 10, "comments": 50}),
        ],
        posted=old,
    )
    _seed(
        "github",
        "2",
        [(now - 2 * D, {"stars": 100, "forks": 1}), (now, {"stars": 100, "forks": 20})],
        posted=old,
    )
    _seed("github", "3", [(now - 2 * D, {"forks": 1}), (now, {"forks": 9})], posted=old)
    _seed("arxiv", "4", [(now - 2 * D, {"upvotes": 1}), (now, {"upvotes": 90})])
    _seed("github", "5", [(now - 2 * D, 10), (now, 40)], posted=old)
    stopped = _seed("hf_daily_papers", "6", [(now - 2 * D, 3), (now, 8)], posted=old)
    with db.SessionLocal() as session:
        session.execute(
            update(SourceRecord)
            .where(SourceRecord.source == "github", SourceRecord.external_id == "5")
            .values(metrics={"stars": "many"})
        )
        session.execute(
            update(SourceRecord)
            .where(SourceRecord.source == "hf_daily_papers")
            .values(tracking_stopped_at=now - D)
        )
        session.commit()

    trending.refresh()  # a non-number metric drops the record, never fails

    assert _deltas("24h") == {stopped: {"hf_daily_papers": 5}}
    assert _deltas("7d") == {stopped: {"hf_daily_papers": 5}}


def test_t1_hf_hub_counts_likes_and_ignores_downloads() -> None:
    now = _now()
    old = now - 60 * D
    grew = _seed(
        "hf_hub",
        "model:1",
        [
            (now - 2 * D, {"likes": 10, "downloads": 100}),
            (now, {"likes": 25, "downloads": 900}),
        ],
        posted=old,
    )
    _seed(
        "hf_hub",
        "model:2",
        [
            (now - 2 * D, {"likes": 5, "downloads": 1}),
            (now, {"likes": 5, "downloads": 99}),
        ],
        posted=old,
    )
    # Created inside both windows: counts from zero (createdAt is the posted time).
    fresh = _seed(
        "hf_hub",
        "dataset:3",
        [(now - H, {"likes": 4, "downloads": 0})],
        posted=now - 3 * H,
    )

    trending.refresh()

    expected = {
        grew: {
            "hf_hub": {
                "source": "hf_hub",
                "metric": "likes",
                "delta": 15,
                "percentile": approx(1.0),
            }
        },
        fresh: {
            "hf_hub": {
                "source": "hf_hub",
                "metric": "likes",
                "delta": 4,
                "percentile": approx(0.5),
            }
        },
    }
    assert _signals("24h") == expected
    assert _signals("7d") == expected


# T3 — percentile


def test_t3_percentile_is_cume_dist_of_positive_deltas_per_source_and_window() -> None:
    now = _now()
    old = now - 60 * D

    def repo(external_id: str, week_ago: int, current: int) -> int:
        return _seed(
            "github",
            external_id,
            [(now - 8 * D, week_ago), (now - 2 * D, 100), (now, current)],
            posted=old,
        )

    r1 = repo("1", 0, 110)  # Δ24h 10, Δ7d 110
    r2 = repo("2", 90, 120)  # Δ24h 20, Δ7d 30
    r3 = repo("3", 50, 120)  # Δ24h 20, Δ7d 70
    _seed("github", "4", [(now - 8 * D, 50)], posted=old)  # Δ 0
    _seed("github", "5", [(now - 8 * D, 80), (now - H, 70)], posted=old)  # Δ < 0
    story = _seed("hackernews", "6", [(now - 2 * D, 5), (now, 6)], posted=old)

    trending.refresh()

    assert _deltas("24h") == {
        r1: {"github": 10},
        r2: {"github": 20},
        r3: {"github": 20},
        story: {"hackernews": 1},
    }
    assert _percentiles("24h") == {
        r1: {"github": approx(1 / 3)},
        r2: {"github": approx(1.0)},
        r3: {"github": approx(1.0)},
        story: {"hackernews": approx(1.0)},
    }
    assert _percentiles("7d") == {
        r1: {"github": approx(1.0)},
        r2: {"github": approx(1 / 3)},
        r3: {"github": approx(2 / 3)},
        story: {"hackernews": approx(1.0)},
    }


# T4 — document score


def test_t4_score_sums_the_best_percentile_of_each_source() -> None:
    now = _now()
    old = now - 60 * D

    def grew(by: int) -> list[tuple[datetime, int | dict[str, int]]]:
        return [(now - 2 * D, 100), (now, 100 + by)]

    doc = _seed("github", "1", grew(50), posted=old)  # only repo: p 1
    _seed("hackernews", "2", grew(5), posted=old, key="github:1")  # HN p 0.5
    other = _seed("hackernews", "3", grew(10), posted=old)  # HN p 1
    shared = _seed("hackernews", "4", grew(3), posted=old, key="url:shared")  # 0.25
    _seed("hackernews", "5", grew(7), posted=old, key="url:shared")  # 0.75

    trending.refresh()

    items = {item["id"]: item for item in _ok(window="24h")["items"]}
    assert set(items) == {doc, other, shared}
    assert items[doc]["score"] == approx(1.5)
    assert items[doc]["signals"] == [
        {"source": "github", "metric": "stars", "delta": 50, "percentile": approx(1)},
        {
            "source": "hackernews",
            "metric": "points",
            "delta": 5,
            "percentile": approx(0.5),
        },
    ]
    assert items[shared]["score"] == approx(0.75)
    assert items[shared]["signals"] == [
        {
            "source": "hackernews",
            "metric": "points",
            "delta": 7,
            "percentile": approx(0.75),
        }
    ]
    assert items[other]["score"] == approx(1.0)


# T5 — refresh


def test_t5_api_shows_only_refreshed_data() -> None:
    now = _now()
    first = _seed("github", "1", [(now - 2 * D, 1), (now, 5)], posted=now - 60 * D)
    assert _ok() == {
        "window": "24h",
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
    }

    trending.refresh()
    assert _ids() == [first]

    second = _seed("github", "2", [(now - 2 * D, 1), (now, 9)], posted=now - 60 * D)
    assert _ids() == [first]

    trending.refresh()
    assert set(_ids()) == {first, second}


@contextmanager
def _client(events: list[str]) -> Iterator[None]:
    yield None
    events.append("close")


FLOWS = [
    ("github_discovery", "github", "discover", 1),
    ("github_refresh", "github", "refresh", 1),
    ("hackernews_collect", "hackernews", "collect", 2),
    ("hf_papers_collect", "huggingface", "collect", 3),
    ("hf_hub_collect", "hf_hub", "collect", 3),
]


def _patch_flow(
    monkeypatch: pytest.MonkeyPatch,
    events: list[str],
    module: str,
    collector: str,
    result: Any,
) -> None:
    for client_module in (
        flows.github,
        flows.hackernews,
        flows.huggingface,
        flows.arxiv,
    ):
        monkeypatch.setattr(
            client_module, "make_client", lambda *args, **kwargs: _client(events)
        )

    def collect(*args: Any, **kwargs: Any) -> Any:
        events.append("collect")
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(getattr(flows, module), collector, collect)
    monkeypatch.setattr(flows.trending, "refresh", lambda: events.append("refresh"))


@pytest.mark.parametrize(("flow", "module", "collector", "clients"), FLOWS)
def test_t5_each_flow_refreshes_once_after_its_collector(
    monkeypatch: pytest.MonkeyPatch,
    flow: str,
    module: str,
    collector: str,
    clients: int,
) -> None:
    events: list[str] = []
    result = None if flow == "github_discovery" else 7
    _patch_flow(monkeypatch, events, module, collector, result)

    assert getattr(flows, flow).fn() == result
    assert events == ["collect", *["close"] * clients, "refresh"]


@pytest.mark.parametrize(("flow", "module", "collector", "clients"), FLOWS)
def test_t5_flow_does_not_refresh_when_its_collector_raises(
    monkeypatch: pytest.MonkeyPatch,
    flow: str,
    module: str,
    collector: str,
    clients: int,
) -> None:
    events: list[str] = []
    _patch_flow(monkeypatch, events, module, collector, RuntimeError("boom"))

    with pytest.raises(RuntimeError, match="boom"):
        getattr(flows, flow).fn()
    assert "refresh" not in events


def test_t5_flow_fails_when_refresh_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []
    _patch_flow(monkeypatch, events, "hackernews", "collect", 7)

    def broken() -> None:
        raise RuntimeError("refresh failed")

    monkeypatch.setattr(flows.trending, "refresh", broken)
    with pytest.raises(RuntimeError, match="refresh failed"):
        flows.hackernews_collect.fn()


# T6 — GET /trending


@pytest.fixture
def dataset() -> dict[str, int]:
    """24h scores: b 1.5 (github 0.5 + HN 1), a 1, d 1, c 0.5; e trends in 7d only."""
    now = _now()
    old = now - 60 * D

    def grew(by: int) -> list[tuple[datetime, int | dict[str, int]]]:
        return [(now - 2 * D, 100), (now, 100 + by)]

    a = _seed("github", "a", grew(50), posted=old, topics=["Rust", "cli"])
    b = _seed("github", "b", grew(20), posted=old, topics=["python"])
    _seed("hackernews", "b", grew(9), posted=old, key="github:b")
    c = _seed("hackernews", "c", grew(4), posted=old, topics=["rust"])
    d = _seed("hf_daily_papers", "d", grew(3), posted=old, key="paper:d")
    # arxiv is the paper's home source, so it rewrites published_at.
    _seed("arxiv", "d", [(now, {})], key="paper:d", posted=old, metadata={})
    e = _seed("github", "e", [(now - 5 * D, 10), (now - 2 * D, 30)], posted=old)
    trending.refresh()
    return {"a": a, "b": b, "c": c, "d": d, "e": e, "old": int(old.timestamp())}


def test_t6_defaults_to_24h_ordered_by_score_then_id(dataset: dict[str, int]) -> None:
    body = _ok()

    assert body["window"] == "24h"
    assert (body["total"], body["page"], body["page_size"]) == (4, 1, 20)
    assert [item["id"] for item in body["items"]] == [
        dataset["b"],
        dataset["d"],  # ties with a on score; higher id first
        dataset["a"],
        dataset["c"],
    ]
    paper = body["items"][1]
    assert paper["published_at"] is not None
    assert datetime.fromisoformat(paper["published_at"]).timestamp() == approx(
        dataset["old"], abs=1
    )
    assert {k: v for k, v in paper.items() if k != "published_at"} == {
        "id": dataset["d"],
        "type": "paper",
        "title": "Title paper:d",
        "description": None,
        "canonical_url": "https://example.com/paper:d",
        "topics": [],
        "sources": ["arxiv", "hf_daily_papers"],
        "score": approx(1.0),
        "signals": [
            {
                "source": "hf_daily_papers",
                "metric": "upvotes",
                "delta": 3,
                "percentile": approx(1.0),
            }
        ],
    }


def test_t6_window_7d(dataset: dict[str, int]) -> None:
    body = _ok(window="7d")

    assert body["window"] == "7d"
    assert dataset["e"] in [item["id"] for item in body["items"]]
    assert dataset["e"] not in _ids(window="24h")


@pytest.mark.parametrize(
    "params",
    [
        {"window": "30d"},
        {"window": ""},
        {"window": "1h"},
        {"source": "arxiv"},
        {"source": ""},
        {"source": "reddit"},
        {"topic": "x" * 101},
        {"page": 0},
        {"page": 10001},
        {"page_size": 0},
        {"page_size": 101},
    ],
)
def test_t6_rejects_invalid_params(params: dict[str, Any]) -> None:
    assert _get(**params).status_code == 422


def test_t6_source_filter_keeps_every_source_in_score_and_signals(
    dataset: dict[str, int],
) -> None:
    body = _ok(source="hackernews")

    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [dataset["b"], dataset["c"]]
    both = body["items"][0]
    assert both["score"] == approx(1.5)
    assert [signal["source"] for signal in both["signals"]] == ["github", "hackernews"]
    assert both["sources"] == ["github", "hackernews"]
    assert _ids(source="github") == [dataset["b"], dataset["a"]]
    assert _ids(source="hf_daily_papers") == [dataset["d"]]


def test_t6_topic_filter_is_normalized(dataset: dict[str, int]) -> None:
    assert _ids(topic=" Rust ") == [dataset["a"], dataset["c"]]
    assert _ids(topic="\x00rust") == [dataset["a"], dataset["c"]]
    assert _ok(topic="   ")["total"] == 4


def test_t6_pagination(dataset: dict[str, int]) -> None:
    first = _ok(page_size=3)
    assert (first["total"], first["page"], first["page_size"]) == (4, 1, 3)
    assert [item["id"] for item in first["items"]] == [
        dataset["b"],
        dataset["d"],
        dataset["a"],
    ]
    assert _ids(page_size=3, page=2) == [dataset["c"]]
    beyond = _ok(page_size=3, page=3)
    assert (beyond["items"], beyond["total"]) == ([], 4)


def test_t6_empty_view() -> None:
    trending.refresh()
    assert _ok(window="7d") == {
        "window": "7d",
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
    }
