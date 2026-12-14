"""arXiv category RSS collector: feeds, cross-list merge, paper writes, checkpoints."""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_huggingface import (
    ARXIV_BASE,
    BOOM,
    REPOS,
    Handler,
    arxiv_handler,
    count,
    document,
    entry,
    feed,
    github_handler,
    ids,
    record,
    records,
    relations,
    seed,
)

from techintel import arxiv, db, flows
from techintel.models import Checkpoint, Document, DocumentRelation, SourceRecord
from techintel.store import save_checkpoint

NOW = datetime(2026, 12, 14, 6, 10, tzinfo=UTC)
LATER = NOW + timedelta(hours=2)
EARLIER = NOW - timedelta(days=3)
RSS_BASE = "https://rss.arxiv.org"
CATEGORIES = ("cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.SE", "stat.ML")
PUB_DATE = "Mon, 14 Dec 2026 00:00:00 -0500"
TODAY = "2026-12-14"
A, B, C, D, E, F = (f"2612.0000{n}" for n in range(1, 7))


# ---------------------------------------------------------------- helpers


def item(pid: str, announce: str | None = "new", *, guid: str | None = None) -> str:
    """One <item> shaped like rss.arxiv.org/rss/<category>; announce=None drops it."""
    parts = [
        f"<title>Paper {pid}</title>",
        f"<link>https://arxiv.org/abs/{pid}</link>",
        f"<description>arXiv:{pid}v1 Announce Type: {announce}\n"
        f"Abstract: Abstract of {pid}.</description>",
        '<guid isPermaLink="false">'
        + escape(guid if guid is not None else f"oai:arXiv.org:{pid}v1")
        + "</guid>",
        "<category>cs.AI</category>",
        f"<pubDate>{PUB_DATE}</pubDate>",
    ]
    if announce is not None:
        parts.append(f"<arxiv:announce_type>{announce}</arxiv:announce_type>")
    parts.append("<dc:rights>http://creativecommons.org/licenses/by/4.0/</dc:rights>")
    parts.append("<dc:creator>Ada Lovelace, Alan Turing</dc:creator>")
    return "<item>" + "".join(parts) + "</item>"


def rss(category: str, items: list[str], *, pub_date: str | None = PUB_DATE) -> str:
    """An RSS 2.0 channel as arXiv serves it; pub_date=None drops the channel date."""
    channel_date = "" if pub_date is None else f"<pubDate>{escape(pub_date)}</pubDate>"
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss xmlns:arxiv="http://arxiv.org/schemas/atom"'
        ' xmlns:dc="http://purl.org/dc/elements/1.1/"'
        ' xmlns:atom="http://www.w3.org/2005/Atom"'
        ' xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0">'
        f"<channel><title>{category} updates on arXiv.org</title>"
        f"<link>http://rss.arxiv.org/rss/{category}</link>"
        f"<description>{category} updates on the arXiv.org e-print archive."
        "</description>"
        f'<atom:link href="https://rss.arxiv.org/rss/{category}" rel="self"'
        ' type="application/rss+xml"/>'
        "<docs>http://www.rssboard.org/rss-specification</docs>"
        "<language>en-us</language>"
        "<lastBuildDate>Mon, 14 Dec 2026 05:00:00 +0000</lastBuildDate>"
        "<managingEditor>rss-help@arxiv.org</managingEditor>"
        + channel_date
        + "<skipDays><day>Saturday</day><day>Sunday</day></skipDays>"
        + "".join(items)
        + "</channel></rss>"
    )


Feeds = dict[str, str | httpx.Response]


@dataclass
class Calls:
    rss: list[httpx.Request] = field(default_factory=lambda: [])
    arxiv: list[httpx.Request] = field(default_factory=lambda: [])
    github: list[str] = field(default_factory=lambda: [])


def rss_handler(feeds: Feeds, requests: list[httpx.Request]) -> Handler:
    """Missing categories answer an empty feed."""

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        category = request.url.path.removeprefix("/rss/")
        assert category in CATEGORIES, request.url.path
        body = feeds.get(category, rss(category, []))
        if isinstance(body, httpx.Response):
            return body
        return httpx.Response(
            200, text=body, headers={"content-type": "application/rss+xml"}
        )

    return handler


def run(
    feeds: Feeds | None = None,
    *,
    seen_at: datetime = NOW,
    entries: dict[str, str] | None = None,
    arxiv_responses: list[httpx.Response] | None = None,
    repos: dict[str, Any] | None = None,
    calls: Calls | None = None,
) -> int:
    calls = calls if calls is not None else Calls()
    return arxiv.collect(
        httpx.Client(
            base_url=RSS_BASE,
            transport=httpx.MockTransport(rss_handler(feeds or {}, calls.rss)),
            follow_redirects=True,
        ),
        httpx.Client(
            base_url=ARXIV_BASE,
            transport=httpx.MockTransport(
                arxiv_handler(entries, list(arxiv_responses or []), [], calls.arxiv)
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


def checkpoints(session: Session) -> dict[str, tuple[str | None, datetime]]:
    session.expire_all()
    return {
        checkpoint.scope: (checkpoint.cursor, checkpoint.last_success_at)
        for checkpoint in session.scalars(
            select(Checkpoint).where(Checkpoint.source == "arxiv")
        )
    }


def every_category(
    value: tuple[str | None, datetime], *, but: tuple[str, ...] = ()
) -> dict[str, tuple[str | None, datetime]]:
    return {f"rss:{category}": value for category in CATEGORIES if category not in but}


def pacing(monkeypatch: pytest.MonkeyPatch, calls: Calls) -> list[tuple[float, int]]:
    """Each sleep as (seconds, arXiv requests made before it)."""
    made: list[tuple[float, int]] = []
    monkeypatch.setattr(
        time,
        "sleep",
        lambda seconds: made.append((seconds, len(calls.rss) + len(calls.arxiv))),
    )
    return made


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]


@pytest.fixture
def session() -> Iterator[Session]:
    with db.SessionLocal() as s:
        yield s


@pytest.fixture(autouse=True)
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    calls: list[float] = []
    monkeypatch.setattr(time, "sleep", calls.append)
    return calls


# ---------------------------------------------------------------- 2. reading RSS


def test_2_make_rss_client_points_at_rss_arxiv() -> None:
    with arxiv.make_rss_client() as client:
        assert str(client.base_url).rstrip("/") == RSS_BASE
        assert client.timeout.read == 60
        assert client.follow_redirects is True


def test_2_categories_are_the_six_feeds_in_order() -> None:
    assert arxiv.CATEGORIES == CATEGORIES


def test_2_requests_each_category_feed_in_order(session: Session) -> None:
    calls = Calls()

    assert run(calls=calls) == 0

    assert [(r.method, r.url.path) for r in calls.rss] == [
        ("GET", f"/rss/{category}") for category in CATEGORIES
    ]


def test_2_only_new_and_cross_items_are_looked_up(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    feeds: Feeds = {
        "cs.AI": rss(
            "cs.AI",
            [
                item(A, "new"),
                item(B, "cross"),
                item(C, "replace"),
                item(D, "replace-cross"),
                item(E, None),
                item(F, "withdrawn"),
            ],
        )
    }
    calls = Calls()

    with caplog.at_level(logging.WARNING):
        assert run(feeds, calls=calls) == 2

    assert [ids(r) for r in calls.arxiv] == [[A, B]]
    assert set(records(session, "arxiv")) == {A, B}
    assert not any(pid in caplog.text for pid in (C, D, E))
    # Skipped item types do not hold back the category's checkpoint.
    assert checkpoints(session)["rss:cs.AI"] == (TODAY, NOW)


def test_2_invalid_guid_is_skipped_with_warning(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    feeds: Feeds = {
        "cs.AI": rss(
            "cs.AI",
            [
                item(A, guid=f"  oai:arXiv.org:{A}v3\n"),
                item(B, guid="oai:arXiv.org:hep-th/9901001v1"),
                item(C, guid=f"oai:arXiv.org:{C}"),
                item(D, guid=f"https://arxiv.org/abs/{D}v1"),
            ],
        )
    }
    calls = Calls()

    with caplog.at_level(logging.WARNING):
        assert run(feeds, calls=calls) == 1

    assert [ids(r) for r in calls.arxiv] == [[A]]
    assert set(records(session, "arxiv")) == {A}
    text = "\n".join(warnings(caplog))
    assert "hep-th/9901001" in text
    assert C in text
    assert D in text
    # Invalid items are not counted, so the category still checkpoints.
    assert checkpoints(session)["rss:cs.AI"] == (TODAY, NOW)


def test_2_duplicate_id_in_one_feed_counts_once(session: Session) -> None:
    calls = Calls()

    assert run({"cs.AI": rss("cs.AI", [item(A), item(A, "cross")])}, calls=calls) == 1

    assert [ids(r) for r in calls.arxiv] == [[A]]


@pytest.mark.parametrize(
    ("failure", "error"),
    [
        (httpx.Response(500, text="Server Error"), httpx.HTTPError),
        (httpx.Response(200, text="<rss><channel><item>"), ET.ParseError),
    ],
    ids=["http-500", "broken-xml"],
)
def test_2_feed_error_raises_and_writes_nothing(
    session: Session, failure: httpx.Response, error: type[Exception]
) -> None:
    feeds: Feeds = {
        "cs.AI": rss("cs.AI", [item(A)]),
        "cs.LG": rss("cs.LG", [item(B)]),
        "cs.CL": failure,
    }
    calls = Calls()

    with pytest.raises(error):
        run(feeds, calls=calls)

    assert [r.url.path for r in calls.rss][:3] == [
        "/rss/cs.AI",
        "/rss/cs.LG",
        "/rss/cs.CL",
    ]
    assert calls.arxiv == []
    assert calls.github == []
    assert count(session, SourceRecord) == 0
    assert count(session, Document) == 0
    assert count(session, Checkpoint) == 0


@pytest.mark.parametrize(
    ("pub_date", "cursor"),
    [
        ("Mon, 14 Dec 2026 00:00:00 -0500", "2026-12-14"),
        # 04:30 UTC on the 15th: the cursor keeps the feed's own date.
        ("Mon, 14 Dec 2026 23:30:00 -0500", "2026-12-14"),
        (None, None),
        ("", None),
        ("not a date", None),
    ],
)
def test_2_cursor_is_the_channel_pub_date_in_the_feed_time_zone(
    session: Session, pub_date: str | None, cursor: str | None
) -> None:
    # The item keeps its own pubDate, which must not stand in for the channel's.
    run({"cs.AI": rss("cs.AI", [item(A)], pub_date=pub_date)})

    assert checkpoints(session)["rss:cs.AI"] == (cursor, NOW)


# ---------------------------------------------------------------- 3. cross-list merge


def test_3_cross_listed_paper_is_written_once(session: Session) -> None:
    feeds: Feeds = {
        "cs.AI": rss("cs.AI", [item(A, "cross")]),
        "cs.LG": rss("cs.LG", [item(B), item(A)]),
    }
    calls = Calls()

    assert run(feeds, calls=calls) == 2

    assert [ids(r) for r in calls.arxiv] == [[A, B]]
    assert set(records(session, "arxiv")) == {A, B}
    assert count(session, SourceRecord) == 2
    assert count(session, Document) == 2
    assert checkpoints(session) == every_category((TODAY, NOW))


def test_3_missing_cross_listed_paper_holds_back_both_categories(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    feeds: Feeds = {
        "cs.AI": rss("cs.AI", [item(A, "cross")]),
        "cs.LG": rss("cs.LG", [item(A), item(B)]),
    }

    with caplog.at_level(logging.WARNING):
        run(feeds, entries={B: entry(B)})

    assert set(records(session, "arxiv")) == {B}
    assert checkpoints(session) == every_category((TODAY, NOW), but=("cs.AI", "cs.LG"))
    text = "\n".join(warnings(caplog))
    assert "cs.AI" in text
    assert "cs.LG" in text


# ---------------------------------------------------------------- 4. paper writes


def test_4_new_paper_maps_to_record_and_document(session: Session) -> None:
    ent = entry(
        A,
        version=2,
        title="Attention\n  Is All\n You Need",
        summary="\n  We propose\n  a model.\n",
        comment="12 pages, 3 figures",
        categories=("cs.AI", "cs.LG"),
        published="2026-12-11T18:00:00Z",
    )
    expected = arxiv.fetch(
        httpx.Client(
            base_url=ARXIV_BASE,
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, text=feed([ent]))
            ),
        ),
        [A],
    )[A]

    run({"cs.AI": rss("cs.AI", [item(A)])}, entries={A: ent})

    rec = record(session, "arxiv", A)
    assert rec.source_url == f"https://arxiv.org/abs/{A}"
    assert rec.meta == expected
    assert rec.metrics == {}
    assert rec.last_seen_at == NOW
    doc = document(session, f"arxiv:{A}")
    assert doc.id == rec.document_id
    assert doc.type == "paper"
    assert doc.title == "Attention Is All You Need"
    assert doc.description == "We propose a model."
    assert doc.topics == ["cs.ai", "cs.lg"]
    assert doc.published_at == datetime(2026, 12, 11, 18, 0, tzinfo=UTC)
    assert doc.canonical_url == f"https://arxiv.org/abs/{A}"
    assert record(session, "hf_daily_papers", A) is None


def test_4_github_link_in_comment_creates_has_code(session: Session) -> None:
    ent = entry(A, comment="Code: github.com/Owner/Repo.")

    run({"cs.AI": rss("cs.AI", [item(A)])}, entries={A: ent}, repos=REPOS)

    rec = record(session, "arxiv", A)
    assert relations(session) == {(f"arxiv:{A}", "github:101", "has_code", 1.0, rec.id)}


def test_4_unavailable_repo_keeps_paper_without_relation(session: Session) -> None:
    ent = entry(A, summary="Code at https://github.com/owner/repo")

    run(
        {"cs.AI": rss("cs.AI", [item(A)])},
        entries={A: ent},
        repos={"/repos/owner/repo": (404, {"message": "Not Found"})},
    )

    assert record(session, "arxiv", A) is not None
    assert relations(session) == set()
    assert checkpoints(session)["rss:cs.AI"] == (TODAY, NOW)


def test_4_paper_with_an_arxiv_record_is_not_looked_up(session: Session) -> None:
    seed(session, "arxiv", A, {"id": f"http://arxiv.org/abs/{A}v1"})
    seed(session, "hf_daily_papers", B, {"paper": {"id": B}})
    calls = Calls()

    assert run({"cs.AI": rss("cs.AI", [item(A), item(B)])}, calls=calls) == 2

    assert [ids(r) for r in calls.arxiv] == [[B]]
    assert set(records(session, "arxiv")) == {A, B}
    # A's record from an earlier run (or from HF) counts as present.
    assert checkpoints(session)["rss:cs.AI"] == (TODAY, NOW)


def test_4_no_new_ids_means_no_lookup_and_five_sleeps(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(session, "arxiv", A, {"id": f"http://arxiv.org/abs/{A}v1"})
    calls = Calls()
    made = pacing(monkeypatch, calls)

    run({"cs.AI": rss("cs.AI", [item(A)])}, calls=calls)

    assert calls.arxiv == []
    assert calls.github == []
    assert made == [(3, n) for n in range(1, 6)]


def many(n: int) -> list[str]:
    return [f"2612.{i:05d}" for i in range(1, n + 1)]


def test_4_batches_of_100_with_3s_between_every_arxiv_request(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    pids = many(101)
    calls = Calls()
    made = pacing(monkeypatch, calls)

    assert run({"cs.LG": rss("cs.LG", [item(pid) for pid in pids])}, calls=calls) == 101

    assert [ids(r) for r in calls.arxiv] == [pids[:100], pids[100:]]
    # 6 RSS + 2 id_list requests: 3 s between each pair, none before the first.
    assert made == [(3, n) for n in range(1, 8)]
    assert len(records(session, "arxiv")) == 101


def test_4_failed_batch_is_skipped_paced_and_retried_next_run(
    session: Session, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    pids = many(101)
    feeds: Feeds = {"cs.LG": rss("cs.LG", [item(pid) for pid in pids])}
    calls = Calls()
    made = pacing(monkeypatch, calls)

    with caplog.at_level(logging.WARNING):
        run(feeds, arxiv_responses=[httpx.Response(500, text="busy")], calls=calls)

    assert len(calls.arxiv) == 2
    assert made == [(3, n) for n in range(1, 8)]
    assert set(records(session, "arxiv")) == {pids[100]}
    assert pids[0] in caplog.text
    assert "rss:cs.LG" not in checkpoints(session)

    again = Calls()
    run(feeds, seen_at=LATER, calls=again)

    assert [ids(r) for r in again.arxiv] == [pids[:100]]
    assert len(records(session, "arxiv")) == 101
    assert checkpoints(session)["rss:cs.LG"] == (TODAY, LATER)


# ---------------------------------------------------------------- 5. checkpoints


def test_5_full_run_writes_a_checkpoint_per_category(session: Session) -> None:
    feeds: Feeds = {
        "cs.AI": rss("cs.AI", [item(A)]),
        "stat.ML": rss("stat.ML", [item(B, "cross")]),
    }

    run(feeds)

    assert checkpoints(session) == every_category((TODAY, NOW))
    assert count(session, Checkpoint) == 6


def test_5_empty_feeds_still_write_checkpoints(
    session: Session, sleeps: list[float]
) -> None:
    assert run() == 0

    assert checkpoints(session) == every_category((TODAY, NOW))
    assert count(session, SourceRecord) == 0
    assert sleeps == [3] * 5


def test_5_missing_entry_keeps_the_old_checkpoint(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    save_checkpoint(session, "arxiv", "rss:cs.CV", "2026-12-11", EARLIER)
    session.commit()
    feeds: Feeds = {
        "cs.AI": rss("cs.AI", [item(A)]),
        "cs.CV": rss("cs.CV", [item(B), item(C)]),
    }

    with caplog.at_level(logging.WARNING):
        run(feeds, entries={A: entry(A), C: entry(C)})

    assert checkpoints(session) == {
        **every_category((TODAY, NOW), but=("cs.CV",)),
        "rss:cs.CV": ("2026-12-11", EARLIER),
    }
    assert any("cs.CV" in message for message in warnings(caplog))


def test_5_resolver_error_holds_back_the_checkpoint_until_a_rerun(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    ent = entry(
        A,
        summary="Code https://github.com/owner/repo and https://github.com/other/thing",
    )
    feeds: Feeds = {"cs.AI": rss("cs.AI", [item(A)])}

    with caplog.at_level(logging.WARNING):
        run(feeds, entries={A: ent}, repos={**REPOS, "/repos/other/thing": BOOM})

    assert record(session, "arxiv", A) is None
    assert relations(session) == set()
    assert A in caplog.text
    assert "other/thing" in caplog.text
    assert checkpoints(session) == every_category((TODAY, NOW), but=("cs.AI",))

    run(feeds, seen_at=LATER, entries={A: ent}, repos=REPOS)

    rec = record(session, "arxiv", A)
    assert rec is not None
    assert relations(session) == {
        (f"arxiv:{A}", "github:101", "has_code", 1.0, rec.id),
        (f"arxiv:{A}", "github:202", "has_code", 1.0, rec.id),
    }
    assert checkpoints(session)["rss:cs.AI"] == (TODAY, LATER)


# ---------------------------------------------------------------- 6. same-day rerun


def test_6_rerun_same_day_creates_no_duplicates(session: Session) -> None:
    feeds: Feeds = {
        "cs.AI": rss("cs.AI", [item(A), item(B, "cross")]),
        "cs.LG": rss("cs.LG", [item(B), item(C)]),
    }
    entries = {
        A: entry(A, comment="https://github.com/owner/repo"),
        B: entry(B),
        C: entry(C),
    }

    assert run(feeds, entries=entries, repos=REPOS) == 3
    totals = (
        count(session, Document),
        count(session, SourceRecord),
        count(session, DocumentRelation),
    )
    # Three papers and one repo, each with one record; one has_code relation.
    assert totals == (4, 4, 1)

    calls = Calls()
    assert run(feeds, seen_at=LATER, entries=entries, repos=REPOS, calls=calls) == 3

    assert len(calls.rss) == 6
    assert calls.arxiv == []
    assert calls.github == []
    assert (
        count(session, Document),
        count(session, SourceRecord),
        count(session, DocumentRelation),
    ) == totals
    assert checkpoints(session) == every_category((TODAY, LATER))


# ---------------------------------------------------------------- flow


@contextmanager
def _client(events: list[Any], name: str) -> Iterator[str]:
    yield name
    events.append(f"close {name}")


def test_flow_collects_then_refreshes_after_its_clients_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[Any] = []
    monkeypatch.setattr(arxiv, "make_rss_client", lambda: _client(events, "rss"))
    monkeypatch.setattr(arxiv, "make_client", lambda: _client(events, "arxiv"))
    monkeypatch.setattr(
        flows.github, "make_client", lambda *a, **k: _client(events, "github")
    )

    def collect(
        rss_client: Any, arxiv_client: Any, github_client: Any, seen_at: datetime
    ) -> int:
        events.append(("collect", rss_client, arxiv_client, github_client))
        assert seen_at.tzinfo is UTC
        return 7

    monkeypatch.setattr(arxiv, "collect", collect)
    monkeypatch.setattr(flows.trending, "refresh", lambda: events.append("refresh"))

    assert flows.arxiv_category_collect.fn() == 7

    assert events[0] == ("collect", "rss", "arxiv", "github")
    assert sorted(events[1:4]) == ["close arxiv", "close github", "close rss"]
    assert events[4:] == ["refresh"]
