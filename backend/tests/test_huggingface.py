"""HF Daily Papers + arXiv collector: mapping, 7-day window, arXiv lookup, has_code."""

import logging
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from xml.sax.saxutils import escape

import httpx
import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, aliased

from techintel import arxiv, db, github, huggingface
from techintel.models import Document, DocumentRelation, MetricSnapshot, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

NOW = datetime(2026, 6, 10, 12, 0, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=4)
TODAY = "2026-06-10"
WINDOW = [(NOW.date() - timedelta(days=n)).isoformat() for n in range(6, -1, -1)]
HF_BASE = "https://huggingface.co/api"
ARXIV_BASE = "https://export.arxiv.org/api"
HF_PUBLISHED = datetime(2026, 6, 8, 17, 59, 12, tzinfo=UTC)
ARXIV_PUBLISHED = datetime(2026, 6, 8, 17, 0, 0, tzinfo=UTC)
PID = "2606.01234"
OWNER_REPO = "https://github.com/owner/repo"

Handler = Callable[[httpx.Request], httpx.Response]
Route = tuple[int, dict[str, Any]]


# ---------------------------------------------------------------- helpers


def hf_item(
    pid: str = PID, *, on: str = TODAY, comments: int | None = 3, **paper: Any
) -> dict[str, Any]:
    """One /daily_papers item submitted on `on`; a paper field set to None drops it."""
    fields: dict[str, Any] = {
        "id": pid,
        "title": f"Paper {pid}",
        "summary": f"HF summary of {pid}.",
        "upvotes": 12,
        "publishedAt": "2026-06-08T17:59:12.000Z",
        "submittedOnDailyAt": f"{on}T13:00:00.000Z",
        "authors": [{"name": "Ada Lovelace"}],
    }
    fields.update(paper)
    item: dict[str, Any] = {
        "paper": {key: value for key, value in fields.items() if value is not None},
        "title": fields["title"],
        "summary": fields["summary"],
        "numComments": comments,
    }
    return {key: value for key, value in item.items() if value is not None}


def entry(
    pid: str = PID,
    *,
    version: int = 1,
    title: str | None = None,
    summary: str | None = None,
    comment: str | None = None,
    authors: tuple[str, ...] = ("Ada Lovelace",),
    categories: tuple[str, ...] = ("cs.CL",),
    published: str = "2026-06-08T17:00:00Z",
    updated: str = "2026-06-09T10:00:00Z",
    doi: str | None = None,
    journal_ref: str | None = None,
) -> str:
    """One Atom <entry> shaped like export.arxiv.org/api/query output."""
    abs_url = f"http://arxiv.org/abs/{pid}v{version}"
    parts = [
        f"<id>{abs_url}</id>",
        f"<updated>{updated}</updated>",
        f"<published>{published}</published>",
        f"<title>{escape(title or f'ArXiv paper {pid}')}</title>",
        f"<summary>{escape(summary or f'ArXiv abstract of {pid}.')}</summary>",
        *(f"<author><name>{escape(name)}</name></author>" for name in authors),
    ]
    if doi is not None:
        parts.append(f"<arxiv:doi>{escape(doi)}</arxiv:doi>")
    if comment is not None:
        parts.append(f"<arxiv:comment>{escape(comment)}</arxiv:comment>")
    if journal_ref is not None:
        parts.append(f"<arxiv:journal_ref>{escape(journal_ref)}</arxiv:journal_ref>")
    parts.append(f'<link href="{abs_url}" rel="alternate" type="text/html"/>')
    parts.append(f'<arxiv:primary_category term="{categories[0]}"/>')
    parts.extend(
        f'<category term="{term}" scheme="http://arxiv.org/schemas/atom"/>'
        for term in categories
    )
    return "<entry>" + "".join(parts) + "</entry>"


ERROR_ENTRY = (
    "<entry><id>http://arxiv.org/api/errors#incorrect_id_format_for_2606.0999x</id>"
    "<title>Error</title><summary>incorrect id format for 2606.0999x</summary>"
    "<updated>2026-06-10T00:00:00-04:00</updated>"
    '<link href="http://arxiv.org/api/errors#incorrect_id_format_for_2606.0999x"'
    ' rel="alternate" type="text/html"/>'
    "<author><name>arXiv api core</name></author></entry>"
)


def feed(entries: list[str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom"'
        ' xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/"'
        ' xmlns:arxiv="http://arxiv.org/schemas/atom">'
        '<link href="http://arxiv.org/api/query" rel="self"'
        ' type="application/atom+xml"/>'
        '<title type="html">ArXiv Query</title>'
        "<id>http://arxiv.org/api/query-id</id>"
        "<updated>2026-06-10T00:00:00-04:00</updated>"
        f"<opensearch:totalResults>{len(entries)}</opensearch:totalResults>"
        + "".join(entries)
        + "</feed>"
    )


def repo_payload(repo_id: int, full_name: str) -> dict[str, Any]:
    return {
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


REPOS: dict[str, Route] = {
    "/repos/owner/repo": (200, repo_payload(101, "Owner/Repo")),
    "/repos/other/thing": (200, repo_payload(202, "other/thing")),
}
BOOM: Route = (500, {"message": "Server Error"})


@dataclass
class Calls:
    hf: list[httpx.Request] = field(default_factory=lambda: [])
    arxiv: list[httpx.Request] = field(default_factory=lambda: [])
    github: list[str] = field(default_factory=lambda: [])


def ids(request: httpx.Request) -> list[str]:
    return request.url.params["id_list"].split(",")


def hf_handler(
    papers: list[dict[str, Any]],
    errors: dict[str, httpx.Response],
    requests: list[httpx.Request],
) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/daily_papers", request.url.path
        requests.append(request)
        params = request.url.params
        if params["date"] in errors:
            return errors[params["date"]]
        items = [
            item
            for item in papers
            if item["paper"]["submittedOnDailyAt"][:10] == params["date"]
        ]
        limit = int(params["limit"])
        start = int(params.get("p", "0")) * limit
        return httpx.Response(200, json=items[start : start + limit])

    return handler


def arxiv_handler(
    entries: dict[str, str] | None,
    responses: list[httpx.Response],
    extra: list[str],
    requests: list[httpx.Request],
) -> Handler:
    """entries=None answers every requested ID; responses are served first."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/query", request.url.path
        requests.append(request)
        if responses:
            return responses.pop(0)
        # arXiv does not keep id_list order.
        found = [
            entry(pid) if entries is None else entries[pid]
            for pid in reversed(ids(request))
            if entries is None or pid in entries
        ]
        return httpx.Response(200, text=feed(found + extra))

    return handler


def github_handler(routes: dict[str, Route], paths: list[str]) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path not in routes:
            raise AssertionError(f"unexpected GitHub request {request.url}")
        status, payload = routes[request.url.path]
        return httpx.Response(status, json=payload)

    return handler


def run(
    papers: list[dict[str, Any]],
    *,
    seen_at: datetime = NOW,
    entries: dict[str, str] | None = None,
    arxiv_responses: list[httpx.Response] | None = None,
    extra_entries: list[str] | None = None,
    hf_errors: dict[str, httpx.Response] | None = None,
    repos: dict[str, Route] | None = None,
    calls: Calls | None = None,
) -> int:
    calls = calls if calls is not None else Calls()
    return huggingface.collect(
        httpx.Client(
            base_url=HF_BASE,
            transport=httpx.MockTransport(
                hf_handler(papers, hf_errors or {}, calls.hf)
            ),
        ),
        httpx.Client(
            base_url=ARXIV_BASE,
            transport=httpx.MockTransport(
                arxiv_handler(
                    entries,
                    list(arxiv_responses or []),
                    list(extra_entries or []),
                    calls.arxiv,
                )
            ),
            follow_redirects=True,
        ),
        httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(github_handler(repos or {}, calls.github)),
            follow_redirects=True,
        ),
        seen_at,
    )


def seed(
    session: Session,
    source: str,
    external_id: str,
    meta: dict[str, Any],
    *,
    key: str | None = None,
    title: str = "Seeded title",
    stopped_at: datetime | None = None,
) -> int:
    key = key or f"arxiv:{external_id}"
    source_url = {
        "hf_daily_papers": f"https://huggingface.co/papers/{external_id}",
        "arxiv": f"https://arxiv.org/abs/{external_id}",
        "hackernews": f"https://news.ycombinator.com/item?id={external_id}",
    }[source]
    record_id = upsert(
        session,
        DocumentIn(
            key, "paper", title, f"https://arxiv.org/abs/{key.removeprefix('arxiv:')}"
        ),
        RecordIn(source, external_id, source_url, meta, {}),
        NOW - timedelta(days=8),
    )
    if stopped_at is not None:
        session.execute(
            update(SourceRecord)
            .where(SourceRecord.id == record_id)
            .values(tracking_stopped_at=stopped_at)
        )
    session.commit()
    return record_id


def seed_repo(session: Session, payload: dict[str, Any]) -> None:
    doc, rec = github.to_upsert(payload)
    upsert(session, doc, rec, NOW - timedelta(days=2))
    session.commit()


def records(session: Session, source: str) -> dict[str, Any]:
    rows = session.execute(
        select(
            SourceRecord.id,
            SourceRecord.external_id,
            SourceRecord.document_id,
            SourceRecord.source_url,
            SourceRecord.meta.label("meta"),
            SourceRecord.metrics,
            SourceRecord.last_seen_at,
            SourceRecord.tracking_stopped_at,
        ).where(SourceRecord.source == source)
    ).all()
    return {row.external_id: row for row in rows}


def record(session: Session, source: str, external_id: str) -> Any:
    return records(session, source).get(external_id)


def document(session: Session, key: str) -> Any:
    return session.execute(
        select(
            Document.id,
            Document.type,
            Document.title,
            Document.canonical_url,
            Document.description,
            Document.topics,
            Document.published_at,
        ).where(Document.canonical_key == key)
    ).one_or_none()


def relations(session: Session) -> set[tuple[Any, ...]]:
    """(paper key, repo key, type, confidence, found_in_record_id) per relation."""
    paper = aliased(Document)
    repo = aliased(Document)
    rows = session.execute(
        select(
            paper.canonical_key,
            repo.canonical_key,
            DocumentRelation.relation_type,
            DocumentRelation.confidence,
            DocumentRelation.found_in_record_id,
        )
        .select_from(DocumentRelation)
        .join(paper, paper.id == DocumentRelation.from_document_id)
        .join(repo, repo.id == DocumentRelation.to_document_id)
    ).all()
    return {tuple(row) for row in rows}


def count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


@pytest.fixture
def session() -> Iterator[Session]:
    with db.SessionLocal() as s:
        yield s


@pytest.fixture(autouse=True)
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    calls: list[float] = []
    monkeypatch.setattr(time, "sleep", calls.append)
    return calls


# ---------------------------------------------------------------- 1. HF mapping


def test_1_hf_item_maps_to_record_and_paper_document(session: Session) -> None:
    item = hf_item()

    assert run([item], arxiv_responses=[httpx.Response(500)]) == 1

    rec = record(session, "hf_daily_papers", PID)
    assert rec.source_url == f"https://huggingface.co/papers/{PID}"
    assert rec.meta == item
    assert rec.metrics == {"upvotes": 12, "comments": 3}
    assert rec.last_seen_at == NOW
    assert rec.tracking_stopped_at is None
    doc = document(session, f"arxiv:{PID}")
    assert doc.id == rec.document_id
    assert doc.type == "paper"
    assert doc.title == f"Paper {PID}"
    assert doc.canonical_url == f"https://arxiv.org/abs/{PID}"
    assert doc.description == f"HF summary of {PID}."
    assert doc.published_at == HF_PUBLISHED
    assert doc.topics == []


def test_1_missing_upvotes_or_comments_count_zero(session: Session) -> None:
    run([hf_item(upvotes=None, comments=None)])

    assert record(session, "hf_daily_papers", PID).metrics == {
        "upvotes": 0,
        "comments": 0,
    }


def test_1_existing_document_keeps_title_until_arxiv_overwrites(
    session: Session,
) -> None:
    seed(session, "hackernews", "77", {"id": 77}, key=f"arxiv:{PID}", title="HN")

    run([hf_item()], arxiv_responses=[httpx.Response(500)])

    doc = document(session, f"arxiv:{PID}")
    assert doc.title == "HN"
    assert doc.description == f"HF summary of {PID}."
    assert doc.published_at == HF_PUBLISHED

    run([hf_item()], seen_at=LATER, entries={PID: entry(title="ArXiv  title")})

    doc = document(session, f"arxiv:{PID}")
    assert doc.title == "ArXiv title"
    assert doc.description == f"ArXiv abstract of {PID}."
    assert doc.published_at == ARXIV_PUBLISHED
    assert count(session, Document) == 1


# ---------------------------------------------------------------- 2. HF window


def test_2_hf_make_client_points_at_api() -> None:
    with huggingface.make_client() as client:
        assert str(client.base_url).rstrip("/") == HF_BASE
        assert client.timeout.read == 30


def test_2_requests_each_day_of_the_7_day_utc_window(session: Session) -> None:
    calls = Calls()

    assert run([], calls=calls) == 0

    assert sorted(request.url.params["date"] for request in calls.hf) == WINDOW
    assert {request.url.params["limit"] for request in calls.hf} == {"100"}
    assert {request.url.params["p"] for request in calls.hf} == {"0"}
    assert calls.arxiv == []


def test_2_full_page_fetches_the_next_page(session: Session) -> None:
    papers = [hf_item(f"2606.{n:05d}") for n in range(150)]
    calls = Calls()

    assert (
        run(
            papers, arxiv_responses=[httpx.Response(500) for _ in range(2)], calls=calls
        )
        == 150
    )

    today = [r.url.params["p"] for r in calls.hf if r.url.params["date"] == TODAY]
    assert today == ["0", "1"]
    assert len(calls.hf) == 8
    assert len(records(session, "hf_daily_papers")) == 150


def test_2_invalid_paper_id_is_skipped_with_warning(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    calls = Calls()

    with caplog.at_level(logging.WARNING):
        assert run([hf_item("abc"), hf_item()], calls=calls) == 1

    assert set(records(session, "hf_daily_papers")) == {PID}
    assert document(session, "arxiv:abc") is None
    assert [ids(request) for request in calls.arxiv] == [[PID]]
    assert "abc" in caplog.text


@pytest.mark.parametrize(
    "response",
    [httpx.Response(500), httpx.Response(200, content=b"<html>busy</html>")],
    ids=["http-500", "not-json"],
)
def test_2_hf_error_raises_and_writes_nothing(
    session: Session, response: httpx.Response
) -> None:
    calls = Calls()

    with pytest.raises((httpx.HTTPError, ValueError)):
        run(
            [hf_item("2606.00001", on=WINDOW[0]), hf_item("2606.00002")],
            hf_errors={WINDOW[3]: response},
            calls=calls,
        )

    assert count(session, SourceRecord) == 0
    assert count(session, Document) == 0
    assert calls.arxiv == []


def test_2_same_id_on_two_days_is_one_record(session: Session) -> None:
    calls = Calls()

    assert run([hf_item(on=WINDOW[5]), hf_item(on=TODAY)], calls=calls) == 1

    assert len(records(session, "hf_daily_papers")) == 1
    assert [ids(request) for request in calls.arxiv] == [[PID]]


# ---------------------------------------------------------------- 3. stop rule


def test_3_stops_tracking_hf_records_older_than_the_window(session: Session) -> None:
    def submitted(pid: str, at: str) -> dict[str, Any]:
        return {"paper": {"id": pid, "submittedOnDailyAt": at}}

    old, edge, bare, done = "2606.00001", "2606.00002", "2606.00003", "2606.00004"
    seed(session, "hf_daily_papers", old, submitted(old, "2026-06-03T23:59:59.000Z"))
    seed(session, "hf_daily_papers", edge, submitted(edge, "2026-06-04T00:00:00.000Z"))
    seed(session, "hf_daily_papers", bare, {"paper": {"id": bare}})
    seed(
        session,
        "hf_daily_papers",
        done,
        submitted(done, "2026-05-01T13:00:00.000Z"),
        stopped_at=NOW - timedelta(days=20),
    )
    seed(
        session,
        "hackernews",
        "77",
        submitted("x", "2026-01-01T00:00:00.000Z"),
        key="arxiv:2606.00005",
    )

    assert run([]) == 0

    assert record(session, "hf_daily_papers", old).tracking_stopped_at == NOW
    assert record(session, "hf_daily_papers", edge).tracking_stopped_at is None
    assert record(session, "hf_daily_papers", bare).tracking_stopped_at is None
    assert record(
        session, "hf_daily_papers", done
    ).tracking_stopped_at == NOW - timedelta(days=20)
    assert record(session, "hackernews", "77").tracking_stopped_at is None


# ---------------------------------------------------------------- 4. arXiv lookup


def test_4_arxiv_make_client_points_at_export_api() -> None:
    with arxiv.make_client() as client:
        assert str(client.base_url).rstrip("/") == ARXIV_BASE
        assert client.timeout.read == 60
        assert client.follow_redirects is True


def test_4_only_papers_without_arxiv_record_are_looked_up(session: Session) -> None:
    known, new = "2606.00001", "2606.00002"
    seed(session, "arxiv", known, {"id": f"http://arxiv.org/abs/{known}v1"})
    calls = Calls()

    assert run([hf_item(known), hf_item(new)], calls=calls) == 2

    assert [ids(request) for request in calls.arxiv] == [[new]]
    assert calls.arxiv[0].url.params["max_results"] == "1"
    assert document(session, f"arxiv:{known}").title == "Seeded title"
    assert record(session, "arxiv", new) is not None


def test_4_second_run_does_not_call_arxiv(session: Session) -> None:
    run([hf_item()])
    calls = Calls()

    assert run([hf_item()], seen_at=LATER, calls=calls) == 1

    assert calls.arxiv == []


def hundred_and_one() -> list[dict[str, Any]]:
    return [
        hf_item(f"2606.{n:05d}", on=TODAY if n < 60 else WINDOW[5]) for n in range(101)
    ]


def test_4_batches_of_at_most_100_ids_with_3s_between_requests(
    session: Session, sleeps: list[float]
) -> None:
    papers = hundred_and_one()
    calls = Calls()

    assert run(papers, calls=calls) == 101

    batches = [ids(request) for request in calls.arxiv]
    assert len(batches) == 2
    assert all(len(batch) <= 100 for batch in batches)
    assert sorted(pid for batch in batches for pid in batch) == sorted(
        item["paper"]["id"] for item in papers
    )
    assert [r.url.params["max_results"] for r in calls.arxiv] == [
        str(len(batch)) for batch in batches
    ]
    assert sleeps == [3]
    assert len(records(session, "arxiv")) == 101


def test_4_failed_batch_is_skipped_and_still_waits_3s(
    session: Session, sleeps: list[float]
) -> None:
    calls = Calls()

    assert (
        run(hundred_and_one(), arxiv_responses=[httpx.Response(500)], calls=calls)
        == 101
    )

    assert len(calls.arxiv) == 2
    assert sleeps == [3]
    assert set(records(session, "arxiv")) == set(ids(calls.arxiv[1]))


def test_4_arxiv_entry_maps_to_record_and_document(session: Session) -> None:
    ent = entry(
        version=2,
        title="Attention\n  Is All\n You Need",
        summary="\n  We propose\n  a model.\n",
        comment="12 pages, 3 figures",
        authors=("Ada Lovelace", "Alan Turing"),
        categories=("cs.CL", "cs.LG"),
        doi="10.1000/xyz",
        journal_ref="NeurIPS 2026",
    )

    run([hf_item()], entries={PID: ent})

    rec = record(session, "arxiv", PID)
    assert rec.source_url == f"https://arxiv.org/abs/{PID}"
    assert rec.metrics == {}
    assert rec.tracking_stopped_at is None
    meta = rec.meta
    assert set(meta) == {
        "id",
        "title",
        "summary",
        "authors",
        "categories",
        "primary_category",
        "comment",
        "published",
        "updated",
        "doi",
        "journal_ref",
    }
    assert meta["id"] == f"http://arxiv.org/abs/{PID}v2"
    assert " ".join(meta["title"].split()) == "Attention Is All You Need"
    assert " ".join(meta["summary"].split()) == "We propose a model."
    assert meta["authors"] == ["Ada Lovelace", "Alan Turing"]
    assert meta["categories"] == ["cs.CL", "cs.LG"]
    assert meta["primary_category"] == "cs.CL"
    assert meta["comment"] == "12 pages, 3 figures"
    assert meta["published"] == "2026-06-08T17:00:00Z"
    assert meta["updated"] == "2026-06-09T10:00:00Z"
    assert meta["doi"] == "10.1000/xyz"
    assert meta["journal_ref"] == "NeurIPS 2026"
    doc = document(session, f"arxiv:{PID}")
    assert doc.id == rec.document_id
    assert doc.type == "paper"
    assert doc.title == "Attention Is All You Need"
    assert doc.description == "We propose a model."
    assert doc.topics == ["cs.cl", "cs.lg"]
    assert doc.published_at == ARXIV_PUBLISHED
    assert doc.canonical_url == f"https://arxiv.org/abs/{PID}"
    snapshots = select(func.count()).where(MetricSnapshot.source_record_id == rec.id)
    assert session.scalar(snapshots) == 0


def test_4_optional_arxiv_fields_default_to_none(session: Session) -> None:
    run([hf_item()], entries={PID: entry()})

    meta = record(session, "arxiv", PID).meta
    assert (meta["comment"], meta["doi"], meta["journal_ref"]) == (None, None, None)


@pytest.mark.parametrize(
    "response",
    [httpx.Response(500), httpx.Response(200, text="<feed><entry>")],
    ids=["http-500", "broken-xml"],
)
def test_4_arxiv_failure_keeps_hf_record_and_retries_next_run(
    session: Session, response: httpx.Response
) -> None:
    assert run([hf_item()], arxiv_responses=[response]) == 1

    assert record(session, "hf_daily_papers", PID) is not None
    assert record(session, "arxiv", PID) is None

    calls = Calls()
    run([hf_item()], seen_at=LATER, calls=calls)

    assert [ids(request) for request in calls.arxiv] == [[PID]]
    assert record(session, "arxiv", PID) is not None


def test_4_missing_and_error_entries_are_skipped(session: Session) -> None:
    a, b, c = "2606.00001", "2606.00002", "2606.00003"
    papers = [hf_item(a), hf_item(b), hf_item(c)]

    run(papers, entries={a: entry(a)}, extra_entries=[ERROR_ENTRY])

    assert set(records(session, "arxiv")) == {a}

    calls = Calls()
    run(papers, seen_at=LATER, calls=calls)

    assert [sorted(ids(request)) for request in calls.arxiv] == [[b, c]]


# ---------------------------------------------------------------- 5. has_code


def test_5_links_in_abstract_comment_and_hf_create_has_code(session: Session) -> None:
    seed_repo(session, repo_payload(101, "Owner/Repo"))
    ent = entry(
        summary="We release code at https://github.com/Owner/Repo.",
        comment="Data: github.com/other/thing",
    )
    calls = Calls()

    run([hf_item(githubRepo=OWNER_REPO)], entries={PID: ent}, repos=REPOS, calls=calls)

    assert calls.github == ["/repos/owner/repo", "/repos/other/thing"]
    arxiv_record = record(session, "arxiv", PID).id
    assert relations(session) == {
        (f"arxiv:{PID}", "github:101", "has_code", 1.0, arxiv_record),
        (f"arxiv:{PID}", "github:202", "has_code", 1.0, arxiv_record),
    }
    assert count(session, Document) == 3


def test_5_link_only_in_hf_github_repo_is_found_in_hf_record(
    session: Session,
) -> None:
    run([hf_item(githubRepo=OWNER_REPO)], repos=REPOS)

    hf_record = record(session, "hf_daily_papers", PID).id
    assert relations(session) == {
        (f"arxiv:{PID}", "github:101", "has_code", 1.0, hf_record)
    }


def test_5_text_link_variants(session: Session) -> None:
    summary = (
        "See github.com/Owner/Repo (code), https://github.com/a/b, and "
        "(https://www.github.com/x/y); also https://github.com/OWNER/repo; "
        "https://gist.github.com/u/abc, https://github.com/features/copilot "
        "and mygithub.com/p/q."
    )
    routes = {
        **REPOS,
        "/repos/a/b": (200, repo_payload(303, "a/b")),
        "/repos/x/y": (200, repo_payload(304, "x/y")),
    }
    calls = Calls()

    run([hf_item()], entries={PID: entry(summary=summary)}, repos=routes, calls=calls)

    assert calls.github == ["/repos/owner/repo", "/repos/a/b", "/repos/x/y"]
    assert {relation[1] for relation in relations(session)} == {
        "github:101",
        "github:303",
        "github:304",
    }


@pytest.mark.parametrize(
    "github_repo", [None, "https://example.com/x", "https://github.com/owner"]
)
def test_5_github_repo_that_is_null_or_not_a_repo_is_skipped(
    session: Session, github_repo: str | None
) -> None:
    item = hf_item()
    item["paper"]["githubRepo"] = github_repo
    calls = Calls()

    run([item], calls=calls)

    assert calls.github == []
    assert relations(session) == set()
    assert record(session, "arxiv", PID) is not None


def test_5_unavailable_repo_keeps_paper_without_relation(session: Session) -> None:
    routes: dict[str, Route] = {"/repos/gone/repo": (404, {"message": "Not Found"})}

    run(
        [hf_item()],
        entries={PID: entry(summary="Code: https://github.com/gone/repo")},
        repos=routes,
    )

    assert record(session, "arxiv", PID) is not None
    assert relations(session) == set()


def test_5_resolver_error_skips_the_paper_until_next_run(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    ent = entry(
        summary="Code https://github.com/owner/repo and https://github.com/other/thing"
    )

    with caplog.at_level(logging.WARNING):
        assert (
            run(
                [hf_item()],
                entries={PID: ent},
                repos={**REPOS, "/repos/other/thing": BOOM},
            )
            == 1
        )

    assert record(session, "hf_daily_papers", PID) is not None
    assert record(session, "arxiv", PID) is None
    assert document(session, "github:101") is not None
    assert relations(session) == set()
    assert PID in caplog.text
    assert "other/thing" in caplog.text

    run([hf_item()], seen_at=LATER, entries={PID: ent}, repos=REPOS)

    assert record(session, "arxiv", PID) is not None
    assert {relation[1] for relation in relations(session)} == {
        "github:101",
        "github:202",
    }


def test_5_github_repo_added_later_links_from_hf_record(session: Session) -> None:
    item = hf_item()
    item["paper"]["githubRepo"] = None
    run([item])
    assert relations(session) == set()

    calls = Calls()
    run([hf_item(githubRepo=OWNER_REPO)], seen_at=LATER, repos=REPOS, calls=calls)

    assert calls.arxiv == []
    assert calls.github == ["/repos/owner/repo"]
    hf_record = record(session, "hf_daily_papers", PID).id
    assert relations(session) == {
        (f"arxiv:{PID}", "github:101", "has_code", 1.0, hf_record)
    }

    calls = Calls()
    run(
        [hf_item(githubRepo=OWNER_REPO)],
        seen_at=LATER + timedelta(hours=4),
        calls=calls,
    )

    assert calls.github == []
    assert len(relations(session)) == 1

    calls = Calls()
    run(
        [hf_item(githubRepo="https://github.com/other/thing")],
        seen_at=LATER + timedelta(hours=8),
        repos=REPOS,
        calls=calls,
    )

    assert calls.github == ["/repos/other/thing"]
    assert {relation[1] for relation in relations(session)} == {
        "github:101",
        "github:202",
    }


def test_5_known_arxiv_paper_new_to_hf_links_its_github_repo(
    session: Session,
) -> None:
    seed(session, "arxiv", PID, {"id": f"http://arxiv.org/abs/{PID}v1"})
    calls = Calls()

    run([hf_item(githubRepo=OWNER_REPO)], repos=REPOS, calls=calls)

    assert calls.arxiv == []
    hf_record = record(session, "hf_daily_papers", PID).id
    assert relations(session) == {
        (f"arxiv:{PID}", "github:101", "has_code", 1.0, hf_record)
    }


def test_5_github_repo_resolver_error_on_known_paper_is_logged(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    item = hf_item()
    item["paper"]["githubRepo"] = None
    run([item])
    changed = hf_item(githubRepo="https://github.com/other/thing")

    with caplog.at_level(logging.WARNING):
        assert run([changed], seen_at=LATER, repos={"/repos/other/thing": BOOM}) == 1

    assert relations(session) == set()
    assert record(session, "hf_daily_papers", PID).meta == changed
    assert "other/thing" in caplog.text


def test_5_two_papers_same_repo_get_two_relations_to_one_repo(
    session: Session,
) -> None:
    a, b = "2606.00001", "2606.00002"

    run(
        [hf_item(a, githubRepo=OWNER_REPO), hf_item(b, githubRepo=OWNER_REPO)],
        repos=REPOS,
    )

    assert {(relation[0], relation[1]) for relation in relations(session)} == {
        (f"arxiv:{a}", "github:101"),
        (f"arxiv:{b}", "github:101"),
    }
    repo_documents = select(func.count()).where(Document.type == "repo")
    assert session.scalar(repo_documents) == 1


def test_5_arxiv_failure_means_no_relation_until_next_run(session: Session) -> None:
    item = hf_item(githubRepo=OWNER_REPO)
    calls = Calls()

    run([item], arxiv_responses=[httpx.Response(500)], calls=calls)

    assert calls.github == []
    assert relations(session) == set()

    run([item], seen_at=LATER, repos=REPOS)

    assert {(relation[0], relation[1]) for relation in relations(session)} == {
        (f"arxiv:{PID}", "github:101")
    }


# ---------------------------------------------------------------- 6. rerun


def test_6_rerun_writes_once_and_snapshots_only_changed_metrics(
    session: Session,
) -> None:
    run([hf_item(githubRepo=OWNER_REPO)], repos=REPOS)
    calls = Calls()

    assert (
        run([hf_item(githubRepo=OWNER_REPO, upvotes=15)], seen_at=LATER, calls=calls)
        == 1
    )

    assert (calls.arxiv, calls.github) == ([], [])
    assert count(session, Document) == 2
    assert len(records(session, "hf_daily_papers")) == 1
    assert len(records(session, "arxiv")) == 1
    assert len(relations(session)) == 1
    hf = record(session, "hf_daily_papers", PID)
    assert hf.metrics == {"upvotes": 15, "comments": 3}
    assert hf.last_seen_at == LATER
    snapshots = session.execute(
        select(
            MetricSnapshot.metric_name,
            MetricSnapshot.collected_at,
            MetricSnapshot.value,
        ).where(MetricSnapshot.source_record_id == hf.id)
    ).all()
    assert sorted(tuple(row) for row in snapshots) == [
        ("comments", NOW, 3),
        ("upvotes", NOW, 12),
        ("upvotes", LATER, 15),
    ]
