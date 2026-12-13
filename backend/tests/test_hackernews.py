"""Hacker News collector: mapping, document attachment, story set, stop rule."""

import json
import threading
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from techintel import db, github, hackernews
from techintel.models import Document, MetricSnapshot, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

NOW = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)
NOW_TS = int(NOW.timestamp())
CUTOFF_TS = NOW_TS - 48 * 3600
LATER = NOW + timedelta(minutes=15)
HN_BASE = "https://hacker-news.firebaseio.com/v0"

Handler = Callable[[httpx.Request], httpx.Response]
Item = dict[str, Any] | httpx.Response | Exception | None


# ---------------------------------------------------------------- helpers


def story(item_id: int, **extra: Any) -> dict[str, Any]:
    """A live story posted an hour before NOW; extra=None drops that field."""
    item: dict[str, Any] = {
        "id": item_id,
        "type": "story",
        "by": "alice",
        "title": f"Story {item_id}",
        "time": NOW_TS - 3600,
        "score": 42,
        "descendants": 7,
        "kids": [9001, 9002],
        "url": f"https://example.com/{item_id}",
    }
    item.update(extra)
    return {key: value for key, value in item.items() if value is not None}


def hn_handler(
    top: list[int] | httpx.Response,
    items: dict[int, Item],
    paths: list[str] | None = None,
) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if paths is not None:
            paths.append(path)
        if path == "/v0/topstories.json":
            return (
                top
                if isinstance(top, httpx.Response)
                else httpx.Response(200, json=top)
            )
        assert path.startswith("/v0/item/") and path.endswith(".json"), path
        value = items.get(int(path.removeprefix("/v0/item/").removesuffix(".json")))
        if isinstance(value, Exception):
            raise value
        if isinstance(value, httpx.Response):
            return value
        return httpx.Response(200, content=json.dumps(value))  # None -> null

    return handler


def hn_client(handler: Handler) -> httpx.Client:
    return httpx.Client(base_url=HN_BASE, transport=httpx.MockTransport(handler))


def github_client(handler: Handler) -> httpx.Client:
    return httpx.Client(
        base_url="https://api.github.com",
        transport=httpx.MockTransport(handler),
        follow_redirects=True,
    )


def no_github(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"unexpected GitHub request {request.url}")


def github_routes(
    routes: dict[str, httpx.Response], paths: list[str] | None = None
) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        if paths is not None:
            paths.append(request.url.path)
        return routes[request.url.path]

    return handler


def run(
    top: list[int] | httpx.Response,
    items: dict[int, Item],
    *,
    github_handler: Handler = no_github,
    seen_at: datetime = NOW,
    paths: list[str] | None = None,
) -> int:
    return hackernews.collect(
        hn_client(hn_handler(top, items, paths)),
        github_client(github_handler),
        seen_at,
    )


def repo_payload(repo_id: int, full_name: str, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": repo_id,
        "node_id": f"R_{repo_id}",
        "full_name": full_name,
        "html_url": f"https://github.com/{full_name}",
        "description": f"repo {repo_id}",
        "created_at": "2026-05-20T08:00:00Z",
        "stargazers_count": 100,
        "forks_count": 10,
        "topics": ["llm"],
    }
    payload.update(extra)
    return payload


def seed_repo(session: Session, payload: dict[str, Any]) -> None:
    doc, rec = github.to_upsert(payload)
    upsert(session, doc, rec, NOW - timedelta(days=2))
    session.commit()


def seed_hn(
    session: Session,
    item_id: int,
    *,
    time: int | None,
    stopped_at: datetime | None = None,
) -> None:
    source_url = f"https://news.ycombinator.com/item?id={item_id}"
    meta: dict[str, Any] = {"id": item_id, "type": "story", "title": f"S{item_id}"}
    if time is not None:
        meta["time"] = time
    upsert(
        session,
        DocumentIn(f"hn:{item_id}", "story", f"S{item_id}", source_url),
        RecordIn("hackernews", str(item_id), source_url, meta, {"points": 1}),
        NOW - timedelta(days=3),
    )
    if stopped_at is not None:
        session.execute(
            text(
                "UPDATE source_records SET tracking_stopped_at = :t "
                "WHERE source = 'hackernews' AND external_id = :i"
            ),
            {"t": stopped_at, "i": str(item_id)},
        )
    session.commit()


def hn_rows(session: Session) -> dict[str, Any]:
    rows = session.execute(
        select(
            SourceRecord.external_id,
            SourceRecord.document_id,
            SourceRecord.source_url,
            SourceRecord.meta.label("meta"),
            SourceRecord.metrics,
            SourceRecord.last_seen_at,
            SourceRecord.tracking_stopped_at,
            Document.canonical_key,
            Document.type,
            Document.title,
            Document.canonical_url,
            Document.description,
            Document.published_at,
        )
        .join(Document, Document.id == SourceRecord.document_id)
        .where(SourceRecord.source == "hackernews")
    ).all()
    return {row.external_id: row for row in rows}


def count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def stopped(session: Session, source: str, external_id: str) -> datetime | None:
    return session.execute(
        select(SourceRecord.tracking_stopped_at).where(
            SourceRecord.source == source, SourceRecord.external_id == external_id
        )
    ).scalar_one()


def posted(item: dict[str, Any]) -> datetime:
    return datetime.fromtimestamp(item["time"], UTC)


@pytest.fixture
def session() -> Iterator[Session]:
    with db.SessionLocal() as s:
        yield s


# ---------------------------------------------------------------- 1. mapping


def test_1_url_story_maps_to_link_document_and_record(session: Session) -> None:
    item = story(1, url="https://www.Example.com/post/?utm_source=hn", score=50)

    assert run([1], {1: item}) == 1

    row = hn_rows(session)["1"]
    assert row.canonical_key == "url:https://example.com/post"
    assert row.type == "link"
    assert row.title == "Story 1"
    assert row.canonical_url == "https://www.Example.com/post/?utm_source=hn"
    assert row.description is None
    assert row.published_at == posted(item)
    assert row.source_url == "https://news.ycombinator.com/item?id=1"
    assert row.metrics == {"points": 50, "comments": 7}
    assert row.meta == {key: value for key, value in item.items() if key != "kids"}
    assert row.last_seen_at == NOW
    assert row.tracking_stopped_at is None


def test_1_missing_score_or_descendants_counts_zero(session: Session) -> None:
    items: dict[int, Item] = {
        2: story(2, descendants=None),
        3: story(3, score=None),
    }

    assert run([2, 3], items) == 2

    rows = hn_rows(session)
    assert rows["2"].metrics == {"points": 42, "comments": 0}
    assert rows["3"].metrics == {"points": 0, "comments": 7}


@pytest.mark.parametrize("url", [None, ""])
def test_1_story_without_url_maps_to_hn_story(
    session: Session, url: str | None
) -> None:
    item = story(4, url=url, text="<p>Ask HN: anything?</p>")

    assert run([4], {4: item}) == 1

    row = hn_rows(session)["4"]
    assert row.canonical_key == "hn:4"
    assert row.type == "story"
    assert row.title == "Story 4"
    assert row.canonical_url == "https://news.ycombinator.com/item?id=4"
    assert row.description is None
    assert row.published_at == posted(item)


def test_1_rerun_same_story_one_document_one_record(session: Session) -> None:
    run([5], {5: story(5, score=10, descendants=2)})
    run([5], {5: story(5, score=15, descendants=2)}, seen_at=LATER)

    assert count(session, Document) == 1
    assert count(session, SourceRecord) == 1
    row = hn_rows(session)["5"]
    assert row.metrics == {"points": 15, "comments": 2}
    assert row.last_seen_at == LATER
    snapshots = session.execute(
        select(
            MetricSnapshot.metric_name,
            MetricSnapshot.collected_at,
            MetricSnapshot.value,
        ).order_by(MetricSnapshot.collected_at, MetricSnapshot.metric_name)
    ).all()
    assert [tuple(s) for s in snapshots] == [
        ("comments", NOW, 2),
        ("points", NOW, 10),
        ("points", LATER, 15),
    ]


# ---------------------------------------------------------------- 2. attachment


def test_2_story_on_known_repo_attaches_to_repo_document(session: Session) -> None:
    payload = repo_payload(123, "Owner/Repo")
    seed_repo(session, payload)
    paths: list[str] = []
    handler = github_routes(
        {"/repos/owner/repo": httpx.Response(200, json=payload)}, paths
    )
    item = story(10, url="https://github.com/Owner/Repo/issues/1")

    assert run([10], {10: item}, github_handler=handler) == 1

    assert paths == ["/repos/owner/repo"]
    assert count(session, Document) == 1
    row = hn_rows(session)["10"]
    assert row.canonical_key == "github:123"
    assert row.type == "repo"
    assert row.title == "Owner/Repo"
    assert row.published_at == datetime(2026, 5, 20, 8, 0, 0, tzinfo=UTC)
    repo_document_id = session.execute(
        select(SourceRecord.document_id).where(
            SourceRecord.source == "github", SourceRecord.external_id == "123"
        )
    ).scalar_one()
    assert row.document_id == repo_document_id


def test_2_arxiv_and_hf_papers_share_one_paper_document(session: Session) -> None:
    items: dict[int, Item] = {
        11: story(11, url="https://arxiv.org/abs/2401.12345v2"),
        12: story(12, url="https://huggingface.co/papers/2401.12345"),
    }

    assert run([11, 12], items) == 2

    rows = hn_rows(session)
    assert count(session, Document) == 1
    for external_id in ("11", "12"):
        assert rows[external_id].canonical_key == "arxiv:2401.12345"
        assert rows[external_id].type == "paper"
        assert rows[external_id].published_at is None


def test_2_two_stories_same_url_one_document_two_records(session: Session) -> None:
    items: dict[int, Item] = {
        13: story(13, url="https://example.com/same"),
        14: story(14, url="https://example.com/same"),
    }

    assert run([13, 14], items) == 2

    rows = hn_rows(session)
    assert count(session, Document) == 1
    assert rows["13"].document_id == rows["14"].document_id
    assert rows["13"].canonical_key == "url:https://example.com/same"


@pytest.mark.parametrize("status", [404, 451])
def test_2_unavailable_repo_falls_back_to_url_link(
    session: Session, status: int
) -> None:
    handler = github_routes(
        {"/repos/owner/gone": httpx.Response(status, json={"message": "x"})}
    )
    item = story(15, url="https://github.com/owner/gone")

    assert run([15], {15: item}, github_handler=handler) == 1

    row = hn_rows(session)["15"]
    assert row.canonical_key == "url:https://github.com/owner/gone"
    assert row.type == "link"
    assert row.published_at == posted(item)
    assert count(session, Document) == 1


def test_2_resolver_error_skips_only_that_story(session: Session) -> None:
    handler = github_routes({"/repos/owner/broken": httpx.Response(500)})
    items: dict[int, Item] = {
        16: story(16, url="https://github.com/owner/broken"),
        17: story(17),
    }

    assert run([16, 17], items, github_handler=handler) == 1

    assert set(hn_rows(session)) == {"17"}
    assert count(session, Document) == 1


def test_2_broken_url_skips_only_that_story(session: Session) -> None:
    items: dict[int, Item] = {18: story(18, url="http://[x"), 19: story(19)}

    assert run([18, 19], items) == 1

    assert set(hn_rows(session)) == {"19"}


# ---------------------------------------------------------------- 3. resolver once


def test_3_resolver_called_once_for_unchanged_url(session: Session) -> None:
    paths: list[str] = []
    payload = repo_payload(123, "owner/repo")
    handler = github_routes(
        {"/repos/owner/repo": httpx.Response(200, json=payload)}, paths
    )
    run(
        [20],
        {20: story(20, url="https://github.com/owner/repo")},
        github_handler=handler,
    )

    item = story(20, url="https://github.com/owner/repo", score=99)
    assert run([20], {20: item}, seen_at=LATER) == 1

    assert paths == ["/repos/owner/repo"]
    row = hn_rows(session)["20"]
    assert row.canonical_key == "github:123"
    assert row.type == "repo"
    assert row.metrics == {"points": 99, "comments": 7}


def test_3_changed_url_resolves_again_and_moves_record(session: Session) -> None:
    paths: list[str] = []
    handler = github_routes(
        {
            "/repos/owner/repo": httpx.Response(
                200, json=repo_payload(123, "owner/repo")
            ),
            "/repos/owner/other": httpx.Response(
                200, json=repo_payload(456, "owner/other")
            ),
        },
        paths,
    )
    run(
        [21],
        {21: story(21, url="https://github.com/owner/repo")},
        github_handler=handler,
    )

    item = story(21, url="https://github.com/owner/other")
    assert run([21], {21: item}, github_handler=handler, seen_at=LATER) == 1

    assert paths == ["/repos/owner/repo", "/repos/owner/other"]
    assert hn_rows(session)["21"].canonical_key == "github:456"


# ---------------------------------------------------------------- 4. story set


def test_4_make_client_points_at_firebase_v0() -> None:
    with hackernews.make_client() as client:
        assert str(client.base_url) == f"{HN_BASE}/"
        assert client.timeout.read == 30


def test_4_tracked_story_outside_top_is_refreshed_once(session: Session) -> None:
    run([30, 31], {30: story(30, score=10), 31: story(31, score=10)})
    paths: list[str] = []

    items: dict[int, Item] = {30: story(30, score=25), 31: story(31, score=26)}
    assert run([31], items, seen_at=LATER, paths=paths) == 2

    assert sorted(paths) == [
        "/v0/item/30.json",
        "/v0/item/31.json",
        "/v0/topstories.json",
    ]
    rows = hn_rows(session)
    assert rows["30"].metrics["points"] == 25
    assert rows["31"].metrics["points"] == 26


def test_4_skips_items_that_are_not_live_titled_stories(session: Session) -> None:
    items: dict[int, Item] = {
        40: None,
        41: story(41, deleted=True),
        42: story(42, dead=True),
        43: story(43, type="job"),
        44: story(44, title=None),
        45: story(45, title=""),
        46: story(46, time=None),
        47: story(47),
    }

    assert run(list(items), items) == 1

    assert set(hn_rows(session)) == {"47"}


def test_4_window_is_strictly_newer_than_48h(session: Session) -> None:
    items: dict[int, Item] = {
        50: story(50, time=CUTOFF_TS),
        51: story(51, time=CUTOFF_TS + 1),
    }

    assert run([50, 51], items) == 1

    assert set(hn_rows(session)) == {"51"}


def test_4_failed_item_is_skipped_others_written(session: Session) -> None:
    items: dict[int, Item] = {
        60: httpx.Response(500),
        61: httpx.ReadTimeout("timed out"),
        62: story(62),
    }

    assert run([60, 61, 62], items) == 1

    assert set(hn_rows(session)) == {"62"}


def test_4_top_stories_error_raises_and_writes_nothing(session: Session) -> None:
    with pytest.raises(httpx.HTTPError):
        run(httpx.Response(500), {70: story(70)})

    assert count(session, Document) == 0
    assert count(session, SourceRecord) == 0


# ---------------------------------------------------------------- 5. stop rule


def test_5_stops_tracking_stories_older_than_48h(session: Session) -> None:
    seed_hn(session, 80, time=CUTOFF_TS)
    seed_hn(session, 81, time=CUTOFF_TS - 100)
    seed_hn(session, 82, time=CUTOFF_TS + 1)
    seed_hn(session, 83, time=None)
    seed_hn(session, 84, time=CUTOFF_TS - 100, stopped_at=NOW - timedelta(days=1))
    seed_repo(session, repo_payload(123, "owner/repo"))

    run([], {})

    assert stopped(session, "hackernews", "80") == NOW
    assert stopped(session, "hackernews", "81") == NOW
    assert stopped(session, "hackernews", "82") is None
    assert stopped(session, "hackernews", "83") is None
    assert stopped(session, "hackernews", "84") == NOW - timedelta(days=1)
    assert stopped(session, "github", "123") is None


def test_5_stopped_stories_are_not_fetched_again(session: Session) -> None:
    seed_hn(session, 85, time=CUTOFF_TS)
    seed_hn(session, 86, time=CUTOFF_TS + 3600)
    seed_hn(session, 87, time=CUTOFF_TS - 100, stopped_at=NOW - timedelta(days=1))
    run([], {})
    paths: list[str] = []

    run([], {}, seen_at=LATER, paths=paths)

    assert sorted(paths) == ["/v0/item/86.json", "/v0/topstories.json"]


# ---------------------------------------------------------------- 6. concurrency


def test_6_fetches_items_in_parallel_up_to_max_workers(session: Session) -> None:
    items = {item_id: story(item_id) for item_id in range(100, 108)}
    lock = threading.Lock()
    barrier = threading.Barrier(2, timeout=5)
    state = {"active": 0, "peak": 0, "started": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v0/topstories.json":
            return httpx.Response(200, json=list(items))
        with lock:
            state["active"] += 1
            state["started"] += 1
            state["peak"] = max(state["peak"], state["active"])
            first_two = state["started"] <= 2
        try:
            if first_two:
                barrier.wait()  # breaks (and fails the run) if fetches are serial
            item_id = int(path.removeprefix("/v0/item/").removesuffix(".json"))
            return httpx.Response(200, json=items[item_id])
        finally:
            with lock:
                state["active"] -= 1

    written = hackernews.collect(
        hn_client(handler), github_client(no_github), NOW, max_workers=3
    )

    assert written == 8
    assert 2 <= state["peak"] <= 3
    assert len(hn_rows(session)) == 8
