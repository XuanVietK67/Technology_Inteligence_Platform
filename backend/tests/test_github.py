"""GitHub collector: mapping, discovery, refresh, stop rule, resolver, rate limits."""

import json
import re
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from techintel import db, github
from techintel.keys import GitHubRepoRef
from techintel.models import Document, MetricSnapshot, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

NOW = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)
DAY = timedelta(days=1)
ISO = "%Y-%m-%dT%H:%M:%SZ"

Handler = Callable[[httpx.Request], httpx.Response]


# ---------------------------------------------------------------- helpers


def iso(moment: datetime) -> str:
    return moment.strftime(ISO)


def parse_iso(value: str) -> datetime:
    return datetime.strptime(value, ISO).replace(tzinfo=UTC)


def repo_payload(
    repo_id: int, stars: int = 100, forks: int = 10, **extra: Any
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": repo_id,
        "node_id": f"R_{repo_id}",
        "full_name": f"owner/repo{repo_id}",
        "html_url": f"https://github.com/owner/repo{repo_id}",
        "description": f"repo {repo_id}",
        "created_at": "2026-05-20T08:00:00Z",
        "stargazers_count": stars,
        "forks_count": forks,
        "topics": ["llm"],
        "language": "Python",
    }
    payload.update(extra)
    return payload


def graphql_node(payload: dict[str, Any]) -> dict[str, Any]:
    """The node as GraphQL returns it: aliased fields plus raw repositoryTopics."""
    node = {
        key: payload[key]
        for key in (
            "id",
            "node_id",
            "full_name",
            "html_url",
            "description",
            "created_at",
            "stargazers_count",
            "forks_count",
        )
    }
    node["repositoryTopics"] = {
        "nodes": [{"topic": {"name": name}} for name in payload["topics"]]
    }
    return node


def client_for(handler: Handler) -> httpx.Client:
    return httpx.Client(
        base_url="https://api.github.com",
        transport=httpx.MockTransport(handler),
        follow_redirects=True,
    )


def seed_record(
    session: Session,
    repo_id: int,
    *,
    first_seen: datetime = NOW - timedelta(hours=1),
    stars: int = 100,
    forks: int = 10,
    source: str = "github",
    with_node_id: bool = True,
    snapshots: list[tuple[datetime, int]] | None = None,
    started_at: datetime | None = None,
    stopped_at: datetime | None = None,
    **extra: Any,
) -> int:
    payload = repo_payload(repo_id, stars, forks, **extra)
    if not with_node_id:
        del payload["node_id"]
    if source == "github":
        doc = DocumentIn(
            f"github:{repo_id}",
            "repo",
            payload["full_name"],
            payload["html_url"],
            payload["description"],
            payload["topics"],
        )
        rec = RecordIn(
            "github",
            str(repo_id),
            payload["html_url"],
            payload,
            {"stars": stars, "forks": forks},
        )
    else:
        doc = DocumentIn(f"hn:{repo_id}", "story", "story", "https://example.com/s")
        rec = RecordIn(
            source, str(repo_id), "https://example.com/s", payload, {"stars": stars}
        )
    record_id = upsert(session, doc, rec, first_seen)
    if snapshots is not None:
        session.execute(
            delete(MetricSnapshot).where(MetricSnapshot.source_record_id == record_id)
        )
        session.add_all(
            MetricSnapshot(
                source_record_id=record_id,
                metric_name="stars",
                collected_at=collected_at,
                value=value,
            )
            for collected_at, value in snapshots
        )
    if started_at is not None:
        session.execute(
            text("UPDATE source_records SET tracking_started_at = :t WHERE id = :i"),
            {"t": started_at, "i": record_id},
        )
    if stopped_at is not None:
        session.execute(
            text("UPDATE source_records SET tracking_stopped_at = :t WHERE id = :i"),
            {"t": stopped_at, "i": record_id},
        )
    session.commit()
    return record_id


def count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def record_row(session: Session, source: str, external_id: str) -> SourceRecord:
    session.expire_all()
    return session.execute(
        select(SourceRecord).where(
            SourceRecord.source == source, SourceRecord.external_id == external_id
        )
    ).scalar_one()


def stopped_at(session: Session, repo_id: int, source: str = "github") -> Any:
    return record_row(session, source, str(repo_id)).tracking_stopped_at


def started_at(session: Session, repo_id: int) -> Any:
    record_id = record_row(session, "github", str(repo_id)).id
    return session.execute(
        text("SELECT tracking_started_at FROM source_records WHERE id = :i"),
        {"i": record_id},
    ).scalar_one()


def stars_snapshots(session: Session, repo_id: int) -> list[tuple[datetime, int]]:
    record_id = record_row(session, "github", str(repo_id)).id
    rows = session.execute(
        select(MetricSnapshot.collected_at, MetricSnapshot.value)
        .where(
            MetricSnapshot.source_record_id == record_id,
            MetricSnapshot.metric_name == "stars",
        )
        .order_by(MetricSnapshot.collected_at)
    ).all()
    return [(row[0], row[1]) for row in rows]


def search_handler(
    items_for: Callable[[datetime, datetime], list[dict[str, Any]]],
    log: list[tuple[datetime, datetime, int, str, int]],
    min_stars: int = 50,
) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/search/repositories"
        match = re.fullmatch(
            rf"stars:>={min_stars} created:(\S+)\.\.(\S+)", request.url.params["q"]
        )
        assert match, request.url.params["q"]
        start, end = parse_iso(match.group(1)), parse_iso(match.group(2))
        page = int(request.url.params["page"])
        per_page = request.url.params["per_page"]
        items = items_for(start, end)
        log.append((start, end, page, per_page, len(items)))
        capped = items[:1000]
        chunk = capped[(page - 1) * 100 : page * 100]
        return httpx.Response(
            200,
            json={
                "total_count": len(items),
                "incomplete_results": False,
                "items": chunk,
            },
        )

    return handler


def graphql_handler(
    nodes_by_id: Mapping[str, dict[str, Any] | None],
    batches: list[list[str]],
    errors: list[dict[str, Any]] | None = None,
) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/graphql"
        body = json.loads(request.content)
        assert "nodes(ids: $ids)" in body["query"]
        ids = body["variables"]["ids"]
        batches.append(ids)
        payload: dict[str, Any] = {"data": {"nodes": [nodes_by_id[i] for i in ids]}}
        if errors:
            payload["errors"] = errors
        return httpx.Response(200, json=payload)

    return handler


@pytest.fixture
def session() -> Iterator[Session]:
    with db.SessionLocal() as s:
        yield s


# ---------------------------------------------------------------- 1. to_upsert


def check_mapping(doc: DocumentIn, rec: RecordIn, payload: dict[str, Any]) -> None:
    assert doc.canonical_key == "github:42"
    assert doc.type == "repo"
    assert doc.title == payload["full_name"]
    assert doc.canonical_url == payload["html_url"]
    assert doc.description == payload["description"]
    assert list(doc.topics) == payload["topics"]
    assert doc.published_at == datetime(2026, 5, 1, 10, 20, 30, tzinfo=UTC)
    assert doc.published_at is not None and doc.published_at.tzinfo is not None
    assert rec.source == "github"
    assert rec.external_id == "42"
    assert rec.source_url == payload["html_url"]
    assert rec.metadata == payload
    assert rec.metrics == {"stars": payload["stargazers_count"], "forks": 5}


def test_1_to_upsert_rest_payload() -> None:
    payload = repo_payload(
        42,
        stars=77,
        forks=5,
        full_name="octo/cat",
        html_url="https://github.com/octo/cat",
        created_at="2026-05-01T10:20:30Z",
        topics=["LLM", "agents"],
    )
    doc, rec = github.to_upsert(payload)
    check_mapping(doc, rec, payload)


def test_1_to_upsert_graphql_payload_matches_rest() -> None:
    rest = repo_payload(
        42,
        stars=77,
        forks=5,
        full_name="octo/cat",
        html_url="https://github.com/octo/cat",
        created_at="2026-05-01T10:20:30Z",
        topics=["LLM", "agents"],
    )
    aliased = {
        key: rest[key]
        for key in (
            "id",
            "node_id",
            "full_name",
            "html_url",
            "description",
            "created_at",
            "stargazers_count",
            "forks_count",
            "topics",
        )
    }
    rest_doc, rest_rec = github.to_upsert(rest)
    doc, rec = github.to_upsert(aliased)
    check_mapping(doc, rec, aliased)
    assert doc == rest_doc
    assert (rec.source, rec.external_id, rec.source_url, rec.metrics) == (
        rest_rec.source,
        rest_rec.external_id,
        rest_rec.source_url,
        rest_rec.metrics,
    )


# -------------------------------------------------- 2. idempotent discovery


def test_2_discovery_twice_no_duplicates_and_changed_snapshots_only(
    session: Session,
) -> None:
    start, end = NOW - 30 * DAY, NOW
    log: list[tuple[datetime, datetime, int, str, int]] = []
    stars = {1: 100, 2: 200}

    def items(_a: datetime, _b: datetime) -> list[dict[str, Any]]:
        return [repo_payload(i, stars=s, forks=10) for i, s in stars.items()]

    client = client_for(search_handler(items, log))

    github.discover(client, start, end, NOW)
    assert count(session, Document) == 2
    assert count(session, SourceRecord) == 2
    assert count(session, MetricSnapshot) == 4  # stars + forks per record

    stars[1] = 120  # only repo 1 stars change
    later = NOW + timedelta(hours=6)
    github.discover(client, start, end, later)
    assert count(session, Document) == 2
    assert count(session, SourceRecord) == 2
    assert count(session, MetricSnapshot) == 5
    assert stars_snapshots(session, 1) == [(NOW, 100), (later, 120)]
    assert stars_snapshots(session, 2) == [(NOW, 200)]


# ---------------------------------------------------------------- 3. paging


def test_3_paging_and_query_format(session: Session) -> None:
    start, end = NOW - 30 * DAY, NOW
    log: list[tuple[datetime, datetime, int, str, int]] = []
    universe = [repo_payload(i) for i in range(1, 251)]
    client = client_for(search_handler(lambda a, b: universe, log))

    github.discover(client, start, end, NOW)

    assert sorted({entry[2] for entry in log}) == [1, 2, 3]
    assert {entry[3] for entry in log} == {"100"}
    assert {(entry[0], entry[1]) for entry in log} == {(start, end)}
    assert count(session, SourceRecord) == 250


def test_3_query_string_is_exact() -> None:
    start, end = NOW - 30 * DAY, NOW
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params["q"])
        return httpx.Response(200, json={"total_count": 0, "items": []})

    github.save_search_page(client_for(handler), start, end, 1, NOW, min_stars=75)
    assert seen == [f"stars:>=75 created:{iso(start)}..{iso(end)}"]


def test_3_save_search_page_returns_total_count(session: Session) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "total_count": 777,
                "incomplete_results": False,
                "items": [repo_payload(1)],
            },
        )

    total = github.save_search_page(
        client_for(handler), NOW - 30 * DAY, NOW, 1, NOW, min_stars=50
    )
    assert total == 777
    assert count(session, SourceRecord) == 1


# ---------------------------------------------------------------- 4. split


def test_4_split_range_over_1000(session: Session) -> None:
    start, end = NOW - 30 * DAY, NOW
    universe = [
        repo_payload(
            5000 + i,
            created_at=iso(start + timedelta(seconds=1000 * i)),
        )
        for i in range(1500)
    ]

    def items(a: datetime, b: datetime) -> list[dict[str, Any]]:
        return [r for r in universe if a <= parse_iso(r["created_at"]) <= b]

    log: list[tuple[datetime, datetime, int, str, int]] = []
    client = client_for(search_handler(items, log))

    github.discover(client, start, end, NOW)

    assert (start, end, 1, "100", 1500) in log
    assert max(entry[2] for entry in log) <= 10
    leaves = sorted(
        {(a, b) for a, b, page, _pp, total in log if page == 1 and total <= 1000}
    )
    assert len(leaves) >= 2
    for (_a1, b1), (a2, _b2) in zip(leaves, leaves[1:], strict=False):
        assert b1 < a2
    assert count(session, SourceRecord) == 1500
    assert count(session, Document) == 1500


def test_4_discover_uses_injected_save_page() -> None:
    calls: list[tuple[Any, ...]] = []

    def save_page(*args: Any) -> int:
        calls.append(args)
        return 5

    start, end = NOW - 30 * DAY, NOW
    client = client_for(lambda request: httpx.Response(500))
    github.discover(client, start, end, NOW, 60, save_page=save_page)
    assert calls == [(client, start, end, 1, NOW, 60)]


# ---------------------------------------------------------------- 5. refresh


def test_5_refresh_batches_of_100_only_tracked_records(session: Session) -> None:
    payloads = {f"R_{i}": repo_payload(i) for i in range(1, 251)}
    for i in range(1, 251):
        seed_record(session, i)
    seed_record(session, 9001, stopped_at=NOW - DAY)
    seed_record(session, 9002, with_node_id=False)
    seed_record(session, 9003, source="hackernews")

    batches: list[list[str]] = []
    nodes = {nid: graphql_node(p) for nid, p in payloads.items()}
    client = client_for(graphql_handler(nodes, batches))

    stopped = github.refresh(client, NOW)

    assert stopped == 0
    assert [len(b) for b in batches] == [100, 100, 50]
    assert [nid for batch in batches for nid in batch] == [
        f"R_{i}" for i in range(1, 251)
    ]


def test_5_refresh_batch_updates_metrics_snapshot_and_rename(
    session: Session,
) -> None:
    seed_record(
        session,
        1,
        stars=100,
        forks=10,
        first_seen=NOW - timedelta(hours=6),
        full_name="owner/old",
        html_url="https://github.com/owner/old",
    )
    renamed = repo_payload(
        1,
        stars=150,
        forks=12,
        full_name="owner/new",
        html_url="https://github.com/owner/new",
        topics=["Rust"],
    )
    batches: list[list[str]] = []
    client = client_for(graphql_handler({"R_1": graphql_node(renamed)}, batches))

    github.refresh_batch(client, ["R_1"], NOW)

    assert batches == [["R_1"]]
    row = record_row(session, "github", "1")
    assert row.metrics == {"stars": 150, "forks": 12}
    assert row.source_url == "https://github.com/owner/new"
    assert row.meta["full_name"] == "owner/new"
    assert row.meta["topics"] == ["Rust"]
    assert "repositoryTopics" not in row.meta
    assert row.last_seen_at == NOW
    assert stars_snapshots(session, 1)[-1] == (NOW, 150)
    document = session.execute(
        select(Document).where(Document.canonical_key == "github:1")
    ).scalar_one()
    assert document.title == "owner/new"
    assert document.canonical_url == "https://github.com/owner/new"
    assert document.topics == ["rust"]
    assert count(session, Document) == 1


def test_5_refresh_batch_skips_not_found_null_node(session: Session) -> None:
    seed_record(session, 1, stars=100)
    seed_record(session, 2, stars=100)
    updated = repo_payload(2, stars=140)
    batches: list[list[str]] = []
    errors = [
        {
            "type": "NOT_FOUND",
            "path": ["nodes", 0],
            "message": "Could not resolve to a node with the global id of 'R_1'",
        }
    ]
    client = client_for(
        graphql_handler(
            {"R_1": None, "R_2": graphql_node(updated)}, batches, errors=errors
        )
    )

    github.refresh_batch(client, ["R_1", "R_2"], NOW)

    assert record_row(session, "github", "1").metrics["stars"] == 100
    assert record_row(session, "github", "2").metrics["stars"] == 140


def test_5_refresh_batch_other_graphql_error_raises(session: Session) -> None:
    seed_record(session, 1)
    errors = [
        {
            "type": "NOT_FOUND",
            "path": ["nodes", 0],
            "message": "gone",
        },
        {"type": "FORBIDDEN", "message": "Resource protected by SAML"},
    ]
    client = client_for(graphql_handler({"R_1": None, "R_2": None}, [], errors=errors))
    with pytest.raises(RuntimeError):
        github.refresh_batch(client, ["R_1", "R_2"], NOW)


def test_5_refresh_batch_missing_data_raises(session: Session) -> None:
    seed_record(session, 1)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"errors": [{"type": "RATE_LIMITED", "message": "slow down"}]}
        )

    with pytest.raises(RuntimeError):
        github.refresh_batch(client_for(handler), ["R_1"], NOW)


# ---------------------------------------------------------------- 6. stop rule


def test_6_stop_rule_tracked_under_7_days_kept(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 6 * DAY,
        stars=100,
        snapshots=[(NOW - 6 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == 0
    assert stopped_at(session, 1) is None


def test_6_stop_rule_old_and_low_delta_stops(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 10 * DAY,
        stars=105,
        snapshots=[(NOW - 8 * DAY, 100), (NOW, 105)],
    )
    assert github.stop_tracking(session, NOW, 10) == 1
    assert stopped_at(session, 1) == NOW


@pytest.mark.parametrize(
    ("current", "expect_stopped"), [(109, True), (110, False), (500, False)]
)
def test_6_stop_rule_delta_against_threshold(
    session: Session, current: int, expect_stopped: bool
) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 10 * DAY,
        stars=current,
        snapshots=[(NOW - 8 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == int(expect_stopped)
    assert (stopped_at(session, 1) is not None) is expect_stopped


def test_6_stop_rule_exactly_7_days_is_eligible(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 7 * DAY,
        stars=100,
        snapshots=[(NOW - 7 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == 1
    assert stopped_at(session, 1) == NOW


def test_6_stop_rule_baseline_is_latest_snapshot_not_first(session: Session) -> None:
    # first snapshot (0) would give delta 105; latest at/before cutoff (100) gives 5.
    seed_record(
        session,
        1,
        first_seen=NOW - 20 * DAY,
        stars=105,
        snapshots=[(NOW - 20 * DAY, 0), (NOW - 8 * DAY, 100), (NOW - 3 * DAY, 103)],
    )
    assert github.stop_tracking(session, NOW, 10) == 1
    assert stopped_at(session, 1) == NOW


def test_6_stop_rule_snapshot_after_cutoff_is_not_baseline(session: Session) -> None:
    # Only baseline at/before the cutoff is 0 (delta 105); the 104 snapshot is too new.
    seed_record(
        session,
        1,
        first_seen=NOW - 20 * DAY,
        stars=105,
        snapshots=[(NOW - 20 * DAY, 0), (NOW - 3 * DAY, 104)],
    )
    assert github.stop_tracking(session, NOW, 10) == 0
    assert stopped_at(session, 1) is None


def test_6_stop_rule_threshold_parameter(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 10 * DAY,
        stars=120,
        snapshots=[(NOW - 8 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == 0
    assert stopped_at(session, 1) is None
    assert github.stop_tracking(session, NOW, 25) == 1
    assert stopped_at(session, 1) == NOW


def test_6_stop_rule_other_sources_untouched(session: Session) -> None:
    seed_record(
        session,
        7,
        source="hackernews",
        first_seen=NOW - 10 * DAY,
        stars=100,
        snapshots=[(NOW - 8 * DAY, 100)],
    )
    seed_record(
        session,
        1,
        first_seen=NOW - 10 * DAY,
        stars=100,
        snapshots=[(NOW - 8 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == 1
    assert stopped_at(session, 7, "hackernews") is None
    assert stopped_at(session, 1) == NOW


def test_6_stop_rule_no_baseline_keeps(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 10 * DAY,
        stars=100,
        snapshots=[(NOW - 5 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == 0
    assert stopped_at(session, 1) is None


def test_6_stop_rule_recent_tracking_started_at_keeps(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 30 * DAY,
        started_at=NOW - 2 * DAY,
        stars=100,
        snapshots=[(NOW - 20 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == 0
    assert stopped_at(session, 1) is None


def test_6_stop_rule_old_tracking_started_at_stops(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 30 * DAY,
        started_at=NOW - 8 * DAY,
        stars=100,
        snapshots=[(NOW - 20 * DAY, 100)],
    )
    assert github.stop_tracking(session, NOW, 10) == 1
    assert stopped_at(session, 1) == NOW


def test_6_stop_rule_does_not_overwrite_already_stopped(session: Session) -> None:
    earlier = NOW - 3 * DAY
    seed_record(
        session,
        1,
        first_seen=NOW - 20 * DAY,
        stars=100,
        snapshots=[(NOW - 10 * DAY, 100)],
        stopped_at=earlier,
    )
    assert github.stop_tracking(session, NOW, 10) == 0
    assert stopped_at(session, 1) == earlier


def test_6_refresh_stops_after_batches_and_returns_count(session: Session) -> None:
    seed_record(
        session,
        1,
        first_seen=NOW - 10 * DAY,
        stars=100,
        snapshots=[(NOW - 8 * DAY, 100)],
    )
    seed_record(
        session,
        2,
        first_seen=NOW - 10 * DAY,
        stars=100,
        snapshots=[(NOW - 8 * DAY, 50)],
    )
    nodes = {
        "R_1": graphql_node(repo_payload(1, stars=100)),
        "R_2": graphql_node(repo_payload(2, stars=100)),
    }
    client = client_for(graphql_handler(nodes, []))

    assert github.refresh(client, NOW, stop_threshold=10) == 1
    assert stopped_at(session, 1) == NOW
    assert stopped_at(session, 2) is None


# ---------------------------------------------------------------- 7. resolver


def repos_handler(
    routes: dict[str, httpx.Response], paths: list[str] | None = None
) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        if paths is not None:
            paths.append(request.url.path)
        return routes[request.url.path]

    return handler


def test_7_resolver_200_upserts_and_returns_key(session: Session) -> None:
    paths: list[str] = []
    payload = repo_payload(123, stars=900, full_name="octo/cat")
    client = client_for(
        repos_handler({"/repos/octo/cat": httpx.Response(200, json=payload)}, paths)
    )

    key = github.resolve_repo(session, client, GitHubRepoRef("octo", "cat"), NOW)

    assert key == "github:123"
    assert paths == ["/repos/octo/cat"]
    row = record_row(session, "github", "123")
    assert row.metrics == {"stars": 900, "forks": 10}
    assert row.first_seen_at == NOW
    assert row.tracking_stopped_at is None
    assert started_at(session, 123) is None
    assert stars_snapshots(session, 123) == [(NOW, 900)]


def test_7_resolver_301_to_new_name_same_record(session: Session) -> None:
    seed_record(session, 123, full_name="octo/old", first_seen=NOW - 3 * DAY)
    paths: list[str] = []
    payload = repo_payload(
        123,
        full_name="octo/new",
        html_url="https://github.com/octo/new",
    )
    client = client_for(
        repos_handler(
            {
                "/repos/octo/old": httpx.Response(
                    301, headers={"location": "https://api.github.com/repos/octo/new"}
                ),
                "/repos/octo/new": httpx.Response(200, json=payload),
            },
            paths,
        )
    )

    key = github.resolve_repo(session, client, GitHubRepoRef("octo", "old"), NOW)

    assert key == "github:123"
    assert paths == ["/repos/octo/old", "/repos/octo/new"]
    assert count(session, SourceRecord) == 1
    assert count(session, Document) == 1
    assert record_row(session, "github", "123").meta["full_name"] == "octo/new"
    document = session.execute(select(Document)).scalar_one()
    assert document.title == "octo/new"


@pytest.mark.parametrize("status", [404, 451])
def test_7_resolver_unavailable_returns_none_writes_nothing(
    session: Session, status: int
) -> None:
    client = client_for(lambda request: httpx.Response(status, json={"message": "x"}))

    key = github.resolve_repo(session, client, GitHubRepoRef("octo", "gone"), NOW)

    assert key is None
    session.flush()
    assert count(session, Document) == 0
    assert count(session, SourceRecord) == 0
    assert count(session, MetricSnapshot) == 0


def test_7_resolver_server_error_raises(session: Session) -> None:
    client = client_for(lambda request: httpx.Response(500))
    with pytest.raises(httpx.HTTPStatusError):
        github.resolve_repo(session, client, GitHubRepoRef("octo", "cat"), NOW)


def test_7_resolver_restarts_stopped_repo_and_stop_rule_keeps_it(
    session: Session,
) -> None:
    seed_record(
        session,
        123,
        first_seen=NOW - 20 * DAY,
        stars=100,
        snapshots=[(NOW - 10 * DAY, 100)],
        stopped_at=NOW - 15 * DAY,
    )
    payload = repo_payload(123, stars=100)
    client = client_for(
        repos_handler({"/repos/owner/repo123": httpx.Response(200, json=payload)})
    )

    key = github.resolve_repo(session, client, GitHubRepoRef("owner", "repo123"), NOW)

    assert key == "github:123"
    assert stopped_at(session, 123) is None
    assert started_at(session, 123) == NOW
    assert github.stop_tracking(session, NOW + DAY, 10) == 0
    assert stopped_at(session, 123) is None


# ---------------------------------------------------------------- 8. rate limit


FAKE_NOW = 1_000_000.0


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    calls: list[float] = []
    fake_time = SimpleNamespace(sleep=calls.append, time=lambda: FAKE_NOW)
    monkeypatch.setattr(github, "time", fake_time)
    return calls


def sequence_handler(responses: list[httpx.Response], seen: list[int]) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        index = min(len(seen), len(responses) - 1)
        seen.append(index)
        return responses[index]

    return handler


def test_8_remaining_zero_sleeps_until_reset_then_returns(sleeps: list[float]) -> None:
    seen: list[int] = []
    limited = httpx.Response(
        200,
        json={"ok": True},
        headers={
            "x-ratelimit-remaining": "0",
            "x-ratelimit-reset": str(int(FAKE_NOW) + 30),
        },
    )
    client = client_for(sequence_handler([limited], seen))

    response = github.request(client, "GET", "/rate_limit")

    assert response.status_code == 200
    assert sleeps == [31]
    assert len(seen) == 1


def test_8_remaining_zero_reset_in_past_sleeps_one_second(sleeps: list[float]) -> None:
    limited = httpx.Response(
        200,
        headers={
            "x-ratelimit-remaining": "0",
            "x-ratelimit-reset": str(int(FAKE_NOW) - 100),
        },
    )
    client = client_for(sequence_handler([limited], []))

    assert github.request(client, "GET", "/x").status_code == 200
    assert sleeps == [1]


@pytest.mark.parametrize("status", [403, 429])
def test_8_retry_after_sleeps_then_succeeds(sleeps: list[float], status: int) -> None:
    seen: list[int] = []
    client = client_for(
        sequence_handler(
            [httpx.Response(status, headers={"retry-after": "7"}), httpx.Response(200)],
            seen,
        )
    )

    response = github.request(client, "GET", "/x")

    assert response.status_code == 200
    assert sleeps == [7]
    assert seen == [0, 1]


def test_8_primary_limit_403_remaining_zero_sleeps_until_reset(
    sleeps: list[float],
) -> None:
    seen: list[int] = []
    limited = httpx.Response(
        403,
        headers={
            "x-ratelimit-remaining": "0",
            "x-ratelimit-reset": str(int(FAKE_NOW) + 10),
        },
    )
    client = client_for(sequence_handler([limited, httpx.Response(200)], seen))

    assert github.request(client, "GET", "/x").status_code == 200
    assert sleeps == [11]
    assert seen == [0, 1]


def test_8_secondary_limit_body_sleeps_60_then_retries(sleeps: list[float]) -> None:
    seen: list[int] = []
    client = client_for(
        sequence_handler(
            [
                httpx.Response(
                    403, json={"message": "You have exceeded a Secondary Rate Limit."}
                ),
                httpx.Response(200),
            ],
            seen,
        )
    )

    assert github.request(client, "GET", "/x").status_code == 200
    assert sleeps == [60]
    assert seen == [0, 1]


def test_8_other_403_returned_without_sleeping(sleeps: list[float]) -> None:
    seen: list[int] = []
    client = client_for(
        sequence_handler(
            [httpx.Response(403, json={"message": "Resource not accessible"})], seen
        )
    )

    response = github.request(client, "GET", "/x")

    assert response.status_code == 403
    assert sleeps == []
    assert seen == [0]


def test_8_still_limited_after_three_sleeps_raises(sleeps: list[float]) -> None:
    seen: list[int] = []
    client = client_for(
        sequence_handler([httpx.Response(403, headers={"retry-after": "5"})], seen)
    )

    with pytest.raises(httpx.HTTPStatusError):
        github.request(client, "GET", "/x")

    assert sleeps == [5, 5, 5]
    assert len(seen) == 4


def test_8_5xx_returned_untouched(sleeps: list[float]) -> None:
    client = client_for(sequence_handler([httpx.Response(502)], []))

    assert github.request(client, "GET", "/x").status_code == 502
    assert sleeps == []


def test_8_5xx_in_save_search_page_raises(sleeps: list[float]) -> None:
    client = client_for(sequence_handler([httpx.Response(500)], []))

    with pytest.raises(httpx.HTTPStatusError):
        github.save_search_page(client, NOW - 30 * DAY, NOW, 1, NOW)
    assert sleeps == []


# ---------------------------------------------------------------- 9. token


def test_9_missing_token_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        github, "get_settings", lambda: SimpleNamespace(github_token=None)
    )
    with pytest.raises(RuntimeError, match="GITHUB_TOKEN"):
        github.make_client()


def test_9_token_from_settings_sets_headers_and_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        github,
        "get_settings",
        lambda: SimpleNamespace(github_token=SecretStr("from-settings")),
    )
    with github.make_client() as client:
        assert str(client.base_url).rstrip("/") == "https://api.github.com"
        assert client.headers["authorization"] == "Bearer from-settings"
        assert client.headers["accept"] == "application/vnd.github+json"
        assert client.headers["x-github-api-version"] == "2022-11-28"
        assert client.follow_redirects is True
        assert client.timeout.read == 30


def test_9_explicit_token_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        github, "get_settings", lambda: SimpleNamespace(github_token=None)
    )
    with github.make_client("explicit") as client:
        assert client.headers["authorization"] == "Bearer explicit"
