"""arXiv OAI-PMH backfill: harvest pages, checkpoint each page, resume, pacing, 503."""

import logging
import re
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

import httpx
import pytest
from sqlalchemy.orm import Session
from test_arxiv import checkpoints, warnings
from test_huggingface import (
    ARXIV_BASE,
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

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=2)
EARLIER = NOW - timedelta(days=3)
FROM = date(2026, 11, 1)
UNTIL = date(2026, 11, 30)
OAI_BASE = "https://oaipmh.arxiv.org"
CATEGORIES = ("cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.SE", "stat.ML")
A, B, C, D, E, F = (f"2611.0000{n}" for n in range(1, 7))
SKIP = 369
FIRST = {
    "verb": "ListRecords",
    "metadataPrefix": "arXiv",
    "set": "cs:cs:AI",
    "from": "2026-11-01",
    "until": "2026-11-30",
}


# ---------------------------------------------------------------- helpers


def scope(category: str) -> str:
    return f"oai:{category}:2026-11-01:2026-11-30"


def token(category: str, page: int) -> str:
    """A resumption token shaped like arXiv's: an URL-encoded query and a skip."""
    archive, sub = category.split(".")
    return (
        "verb%3DListRecords%26metadataPrefix%3DarXiv"
        "%26from%3D2026-11-01%26until%3D2026-11-30"
        f"%26set%3D{archive}%253A{archive}%253A{sub}%26skip%3D{page * SKIP}"
    )


_TOKEN = re.compile(r".*%26set%3D(\w+)%253A\w+%253A(\w+)%26skip%3D(\d+)")

OAI_OPEN = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"'
    ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
    ' xsi:schemaLocation="http://www.openarchives.org/OAI/2.0/'
    ' http://www.openarchives.org/OAI/2.0/OAI-PMH.xsd">'
    "<responseDate>2026-12-13T14:47:46Z</responseDate>"
)


def oai_record(
    pid: str,
    *,
    identifier: str | None = None,
    deleted: bool = False,
    sets: tuple[str, ...] = ("cs:cs:AI",),
) -> str:
    """One <record> shaped like oaipmh.arxiv.org ListRecords (metadataPrefix=arXiv).

    The metadata carries its own title and a GitHub link: the backfill must ignore
    it and look papers up through id_list instead.
    """
    ident = f"oai:arXiv.org:{pid}" if identifier is None else identifier
    status = ' status="deleted"' if deleted else ""
    header = (
        f"<header{status}><identifier>{escape(ident)}</identifier>"
        "<datestamp>2026-11-15</datestamp>"
        + "".join(f"<setSpec>{s}</setSpec>" for s in sets)
        + "</header>"
    )
    if deleted:
        return f"<record>{header}</record>"
    return (
        f"<record>{header}<metadata>"
        '<arXiv xmlns="http://arxiv.org/OAI/arXiv/">'
        f"<id>{escape(pid)}</id><created>2026-11-15</created>"
        "<authors><author><keyname>Lovelace</keyname>"
        "<forenames>Ada</forenames></author></authors>"
        f"<title>OAI title of {escape(pid)}</title>"
        "<categories>cs.AI</categories>"
        "<abstract>OAI abstract, code at github.com/oai/only</abstract>"
        "</arXiv></metadata></record>"
    )


def list_records(items: list[str], resumption: str | None) -> str:
    """Items are IDs or raw <record> XML; resumption "" is the empty last-page token,
    None drops the token element."""
    if resumption is None:
        tail = ""
    elif resumption:
        tail = (
            "<resumptionToken expirationDate='2026-12-14T00:00:00Z'>"
            f"{resumption}</resumptionToken>"
        )
    else:
        tail = "<resumptionToken/>"
    body = "".join(item if item.startswith("<") else oai_record(item) for item in items)
    return (
        OAI_OPEN + '<request verb="ListRecords" metadataPrefix="arXiv">'
        "http://oaipmh.arxiv.org/oai</request>"
        f"<ListRecords>{body}{tail}</ListRecords></OAI-PMH>"
    )


def oai_error(code: str) -> str:
    return (
        OAI_OPEN + "<request>http://oaipmh.arxiv.org/oai</request>"
        f"<error code='{code}'>OAI error {code}.</error></OAI-PMH>"
    )


def xml(body: str) -> httpx.Response:
    return httpx.Response(200, text=body, headers={"content-type": "text/xml"})


Pages = dict[str, list[list[str]]]
Overrides = dict[int, str | httpx.Response]


@dataclass
class Calls:
    oai: list[httpx.Request] = field(default_factory=lambda: [])
    arxiv: list[httpx.Request] = field(default_factory=lambda: [])
    github: list[str] = field(default_factory=lambda: [])


def oai_handler(
    pages: Pages, overrides: Overrides, requests: list[httpx.Request]
) -> Handler:
    """Pages per category (none: noRecordsMatch); overrides answer the n-th request."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert (request.method, request.url.path) == ("GET", "/oai"), request.url
        index = len(requests)
        requests.append(request)
        if index in overrides:
            answer = overrides[index]
            return answer if isinstance(answer, httpx.Response) else xml(answer)
        params = request.url.params
        assert params["verb"] == "ListRecords", params
        if "resumptionToken" in params:
            match = _TOKEN.fullmatch(params["resumptionToken"])
            if match is None:
                return xml(oai_error("badResumptionToken"))
            category, page = f"{match[1]}.{match[2]}", int(match[3]) // SKIP
        else:
            archive, again, sub = params["set"].split(":")
            assert archive == again, params["set"]
            category, page = f"{archive}.{sub}", 0
        category_pages = pages.get(category, [])
        if not category_pages:
            return xml(oai_error("noRecordsMatch"))
        last = page + 1 == len(category_pages)
        return xml(
            list_records(
                category_pages[page], "" if last else token(category, page + 1)
            )
        )

    return handler


def run(
    pages: Pages | None = None,
    *,
    categories: Sequence[str] = ("cs.AI",),
    from_date: date = FROM,
    until_date: date = UNTIL,
    seen_at: datetime = NOW,
    overrides: Overrides | None = None,
    entries: dict[str, str] | None = None,
    repos: dict[str, Any] | None = None,
    calls: Calls | None = None,
) -> int:
    calls = calls if calls is not None else Calls()
    return arxiv.backfill(
        httpx.Client(
            base_url=OAI_BASE,
            transport=httpx.MockTransport(
                oai_handler(pages or {}, overrides or {}, calls.oai)
            ),
            follow_redirects=True,
        ),
        httpx.Client(
            base_url=ARXIV_BASE,
            transport=httpx.MockTransport(arxiv_handler(entries, [], [], calls.arxiv)),
            follow_redirects=True,
        ),
        httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(github_handler(repos or {}, calls.github)),
            follow_redirects=True,
        ),
        from_date,
        until_date,
        list(categories),
        seen_at,
    )


def pacing(monkeypatch: pytest.MonkeyPatch, calls: Calls) -> list[tuple[float, int]]:
    """Each sleep as (seconds, arXiv requests made before it)."""
    made: list[tuple[float, int]] = []
    monkeypatch.setattr(
        time,
        "sleep",
        lambda seconds: made.append((seconds, len(calls.oai) + len(calls.arxiv))),
    )
    return made


def totals(session: Session) -> tuple[int, int, int]:
    return (
        count(session, Document),
        count(session, SourceRecord),
        count(session, DocumentRelation),
    )


@pytest.fixture
def session() -> Iterator[Session]:
    with db.SessionLocal() as s:
        yield s


@pytest.fixture(autouse=True)
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    calls: list[float] = []
    monkeypatch.setattr(time, "sleep", calls.append)
    return calls


# ---------------------------------------------------------------- 1. arguments


def test_1_make_oai_client_points_at_oaipmh_arxiv() -> None:
    with arxiv.make_oai_client() as client:
        assert str(client.base_url).rstrip("/") == OAI_BASE
        assert client.timeout.read == 120
        assert client.follow_redirects is True


def test_1_from_after_until_raises_before_any_request(session: Session) -> None:
    calls = Calls()

    with pytest.raises(ValueError):
        run({"cs.AI": [[A]]}, from_date=UNTIL, until_date=FROM, calls=calls)

    assert (calls.oai, calls.arxiv, calls.github) == ([], [], [])
    assert count(session, Checkpoint) == 0


def test_1_one_day_window_is_valid(session: Session) -> None:
    calls = Calls()

    assert run({"cs.AI": [[A]]}, until_date=FROM, calls=calls) == 1

    assert dict(calls.oai[0].url.params) == FIRST | {"until": "2026-11-01"}
    assert checkpoints(session) == {"oai:cs.AI:2026-11-01:2026-11-01": (None, NOW)}


def test_1_unknown_category_raises_before_any_request(session: Session) -> None:
    calls = Calls()

    with pytest.raises(ValueError, match=r"math\.CO"):
        run({"cs.AI": [[A]]}, categories=["cs.AI", "math.CO"], calls=calls)

    assert (calls.oai, calls.arxiv, calls.github) == ([], [], [])
    assert count(session, Checkpoint) == 0


@pytest.mark.parametrize(
    ("category", "oai_set"),
    [
        ("cs.AI", "cs:cs:AI"),
        ("cs.LG", "cs:cs:LG"),
        ("cs.CL", "cs:cs:CL"),
        ("cs.CV", "cs:cs:CV"),
        ("cs.SE", "cs:cs:SE"),
        ("stat.ML", "stat:stat:ML"),
    ],
)
def test_1_each_category_harvests_its_oai_set(category: str, oai_set: str) -> None:
    calls = Calls()

    run(categories=[category], calls=calls)

    assert [r.url.params["set"] for r in calls.oai] == [oai_set]


def test_1_duplicate_categories_run_once_in_caller_order() -> None:
    calls = Calls()

    run(categories=["cs.LG", "stat.ML", "cs.LG"], calls=calls)

    assert [r.url.params["set"] for r in calls.oai] == ["cs:cs:LG", "stat:stat:ML"]


def test_1_returns_distinct_valid_ids_from_every_page(session: Session) -> None:
    seed(session, "arxiv", A, {"id": f"http://arxiv.org/abs/{A}v1"})
    pages: Pages = {
        "cs.AI": [
            [A, B, oai_record(E, deleted=True)],
            [B, C, oai_record(F, identifier="oai:arXiv.org:cs/0101001")],
        ],
        "cs.LG": [[C, D]],
    }

    # A already has a record but still counts; deleted and old-style IDs do not.
    assert run(pages, categories=["cs.AI", "cs.LG"]) == 4


# ---------------------------------------------------------------- 2. harvesting


def test_2_first_request_harvests_the_set_and_window() -> None:
    calls = Calls()

    run({"cs.AI": [[A]]}, calls=calls)

    assert [(r.method, r.url.path) for r in calls.oai] == [("GET", "/oai")]
    assert [dict(r.url.params) for r in calls.oai] == [FIRST]


def test_2_next_pages_send_only_the_token_verbatim(session: Session) -> None:
    calls = Calls()

    assert run({"cs.AI": [[A], [B], [C]]}, calls=calls) == 3

    assert "%3D" in token("cs.AI", 1)
    assert [dict(r.url.params) for r in calls.oai] == [
        FIRST,
        {"verb": "ListRecords", "resumptionToken": token("cs.AI", 1)},
        {"verb": "ListRecords", "resumptionToken": token("cs.AI", 2)},
    ]
    assert [ids(r) for r in calls.arxiv] == [[A], [B], [C]]
    assert set(records(session, "arxiv")) == {A, B, C}


def test_2_deleted_headers_are_skipped_silently(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    calls = Calls()

    with caplog.at_level(logging.WARNING):
        assert run({"cs.AI": [[A, oai_record(B, deleted=True)]]}, calls=calls) == 1

    assert [ids(r) for r in calls.arxiv] == [[A]]
    assert set(records(session, "arxiv")) == {A}
    assert B not in caplog.text


def test_2_identifier_that_is_not_a_new_style_id_is_skipped_with_warning(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    page = [
        oai_record(A, identifier=f"  oai:arXiv.org:{A}\n"),
        oai_record(B, identifier="oai:arXiv.org:cs/0101001"),
        oai_record(C, identifier=f"oai:arXiv.org:{C}v2"),
        oai_record(D, identifier=f"https://arxiv.org/abs/{D}"),
    ]
    calls = Calls()

    # Skipped identifiers are not missing papers: the run still succeeds.
    with caplog.at_level(logging.WARNING):
        assert run({"cs.AI": [page]}, calls=calls) == 1

    assert [ids(r) for r in calls.arxiv] == [[A]]
    assert set(records(session, "arxiv")) == {A}
    text = "\n".join(warnings(caplog))
    assert "cs/0101001" in text
    assert C in text
    assert D in text


def test_2_paper_in_two_categories_is_looked_up_once(session: Session) -> None:
    calls = Calls()

    pages: Pages = {"cs.AI": [[A, B]], "cs.LG": [[B, C]]}

    assert run(pages, categories=["cs.AI", "cs.LG"], calls=calls) == 3

    assert [ids(r) for r in calls.arxiv] == [[A, B], [C]]
    assert set(records(session, "arxiv")) == {A, B, C}
    assert count(session, SourceRecord) == 3


def test_2_paper_with_an_arxiv_record_is_not_looked_up(session: Session) -> None:
    seed(session, "arxiv", A, {"id": f"http://arxiv.org/abs/{A}v1"})
    seed(session, "hf_daily_papers", B, {"paper": {"id": B}})
    calls = Calls()

    assert run({"cs.AI": [[A, B]]}, calls=calls) == 2

    # B has only an HF record, so it is looked up; A keeps its earlier record.
    assert [ids(r) for r in calls.arxiv] == [[B]]
    assert set(records(session, "arxiv")) == {A, B}
    assert record(session, "arxiv", A).meta == {"id": f"http://arxiv.org/abs/{A}v1"}


def test_2_new_paper_is_written_like_the_category_collector(session: Session) -> None:
    ent = entry(
        A,
        version=2,
        title="Attention\n  Is All\n You Need",
        summary="\n  We propose\n  a model.\n",
        comment="Code: github.com/Owner/Repo.",
        categories=("cs.AI", "cs.LG"),
        published="2026-11-03T18:00:00Z",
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
    calls = Calls()

    run({"cs.AI": [[A]]}, entries={A: ent}, repos=REPOS, calls=calls)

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
    assert doc.published_at == datetime(2026, 11, 3, 18, 0, tzinfo=UTC)
    assert doc.canonical_url == f"https://arxiv.org/abs/{A}"
    assert relations(session) == {(f"arxiv:{A}", "github:101", "has_code", 1.0, rec.id)}
    # Only OAI pages, id_list lookups and the GitHub repo from id_list: no PDFs,
    # nothing from the OAI metadata.
    assert {r.url.path for r in calls.oai} == {"/oai"}
    assert {r.url.path for r in calls.arxiv} == {"/api/query"}
    assert set(calls.github) == {"/repos/owner/repo"}


# ---------------------------------------------------------------- 3. checkpoints


def test_3_finished_window_saves_none_for_every_category(session: Session) -> None:
    run(
        {"cs.AI": [[A], [B]], "cs.LG": [[C]]},
        categories=["cs.AI", "cs.LG", "cs.CL"],
    )

    assert checkpoints(session) == {
        scope("cs.AI"): (None, NOW),
        scope("cs.LG"): (None, NOW),
        scope("cs.CL"): (None, NOW),
    }


def test_3_last_page_without_a_token_element_also_finishes(session: Session) -> None:
    calls = Calls()

    assert (
        run(
            {"cs.AI": [[A], [B], [C]]},
            overrides={1: list_records([B], None)},
            calls=calls,
        )
        == 2
    )

    assert len(calls.oai) == 2
    assert checkpoints(session) == {scope("cs.AI"): (None, NOW)}


def test_3_interrupted_run_keeps_the_token_of_the_last_written_page(
    session: Session,
) -> None:
    calls = Calls()

    with pytest.raises(httpx.HTTPError):
        run(
            {"cs.AI": [[A], [B], [C]], "cs.LG": [[D]]},
            categories=["cs.AI", "cs.LG"],
            overrides={2: httpx.Response(500, text="Server Error")},
            calls=calls,
        )

    assert len(calls.oai) == 3
    assert set(records(session, "arxiv")) == {A, B}
    assert checkpoints(session) == {scope("cs.AI"): (token("cs.AI", 2), NOW)}


def test_3_rerun_after_an_interruption_resumes_without_duplicates(
    session: Session,
) -> None:
    pages: Pages = {"cs.AI": [[A, B], [C, D]], "cs.LG": [[B, E]]}
    entries = {pid: entry(pid) for pid in (A, B, D, E)} | {
        C: entry(C, comment="Code: github.com/Owner/Repo.")
    }

    with pytest.raises(httpx.HTTPError):
        run(
            pages,
            categories=["cs.AI", "cs.LG"],
            overrides={1: httpx.Response(500, text="Server Error")},
            entries=entries,
            repos=REPOS,
        )

    assert set(records(session, "arxiv")) == {A, B}
    assert checkpoints(session) == {scope("cs.AI"): (token("cs.AI", 1), NOW)}

    calls = Calls()
    assert (
        run(
            pages,
            categories=["cs.AI", "cs.LG"],
            seen_at=LATER,
            entries=entries,
            repos=REPOS,
            calls=calls,
        )
        == 4
    )

    assert dict(calls.oai[0].url.params) == {
        "verb": "ListRecords",
        "resumptionToken": token("cs.AI", 1),
    }
    assert [ids(r) for r in calls.arxiv] == [[C, D], [E]]
    assert set(records(session, "arxiv")) == {A, B, C, D, E}
    # The same totals as one clean run: five papers and one repo, one record each,
    # one has_code relation.
    assert totals(session) == (6, 6, 1)
    assert checkpoints(session) == {
        scope("cs.AI"): (None, LATER),
        scope("cs.LG"): (None, LATER),
    }


def test_3_rerun_of_a_finished_window_starts_over_and_adds_nothing(
    session: Session,
) -> None:
    pages: Pages = {"cs.AI": [[A], [B]]}
    entries = {A: entry(A, comment="https://github.com/owner/repo"), B: entry(B)}

    assert run(pages, entries=entries, repos=REPOS) == 2
    before = totals(session)
    assert before == (3, 3, 1)

    calls = Calls()
    assert run(pages, seen_at=LATER, entries=entries, repos=REPOS, calls=calls) == 2

    assert [dict(r.url.params) for r in calls.oai] == [
        FIRST,
        {"verb": "ListRecords", "resumptionToken": token("cs.AI", 1)},
    ]
    assert calls.arxiv == []
    assert calls.github == []
    assert totals(session) == before
    assert checkpoints(session) == {scope("cs.AI"): (None, LATER)}


def test_3_missing_papers_do_not_hold_the_page_but_fail_the_run(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    pages: Pages = {"cs.AI": [[A, B, E], [C]], "cs.LG": [[D]]}
    calls = Calls()

    with caplog.at_level(logging.WARNING), pytest.raises(RuntimeError) as failure:
        run(
            pages,
            categories=["cs.AI", "cs.LG"],
            entries={pid: entry(pid) for pid in (A, C, D)},
            calls=calls,
        )

    # Later pages and later categories still ran; every checkpoint is saved.
    assert len(calls.oai) == 3
    assert set(records(session, "arxiv")) == {A, C, D}
    assert checkpoints(session) == {
        scope("cs.AI"): (None, NOW),
        scope("cs.LG"): (None, NOW),
    }
    assert any(
        "cs.AI" in message and re.search(r"\b2\b", message)
        for message in warnings(caplog)
    )
    assert re.search(r"\b2\b", str(failure.value))

    calls = Calls()
    assert run(pages, categories=["cs.AI", "cs.LG"], seen_at=LATER, calls=calls) == 5

    assert [ids(r) for r in calls.arxiv] == [[B, E]]
    assert set(records(session, "arxiv")) == {A, B, C, D, E}


# ---------------------------------------------------------------- 4. OAI errors


def test_4_no_records_match_finishes_the_category_with_zero(session: Session) -> None:
    calls = Calls()

    assert run(calls=calls) == 0

    assert len(calls.oai) == 1
    assert calls.arxiv == []
    assert checkpoints(session) == {scope("cs.AI"): (None, NOW)}


def test_4_no_records_match_on_a_token_request_also_finishes(
    session: Session,
) -> None:
    calls = Calls()

    assert (
        run(
            {"cs.AI": [[A], [B]]},
            overrides={1: oai_error("noRecordsMatch")},
            calls=calls,
        )
        == 1
    )

    assert len(calls.oai) == 2
    assert checkpoints(session) == {scope("cs.AI"): (None, NOW)}


def test_4_expired_checkpoint_token_restarts_the_category_once(
    session: Session, caplog: pytest.LogCaptureFixture, sleeps: list[float]
) -> None:
    save_checkpoint(session, "arxiv", scope("cs.AI"), "expired-token", EARLIER)
    session.commit()
    calls = Calls()

    with caplog.at_level(logging.WARNING):
        assert run({"cs.AI": [[A]]}, calls=calls) == 1

    assert [dict(r.url.params) for r in calls.oai] == [
        {"verb": "ListRecords", "resumptionToken": "expired-token"},
        FIRST,
    ]
    assert any("cs.AI" in message for message in warnings(caplog))
    assert set(records(session, "arxiv")) == {A}
    assert checkpoints(session) == {scope("cs.AI"): (None, NOW)}
    # Restart request and the id_list lookup, each after a 3 s pause.
    assert sleeps == [3, 3]


def test_4_bad_token_issued_in_this_run_raises(session: Session) -> None:
    calls = Calls()

    with pytest.raises(RuntimeError, match="badResumptionToken"):
        run(
            {"cs.AI": [[A], [B]]},
            overrides={1: oai_error("badResumptionToken")},
            calls=calls,
        )

    assert len(calls.oai) == 2
    assert checkpoints(session) == {scope("cs.AI"): (token("cs.AI", 1), NOW)}


def test_4_other_oai_error_raises_with_its_code(session: Session) -> None:
    calls = Calls()

    with pytest.raises(RuntimeError, match="badArgument"):
        run({"cs.AI": [[A]]}, overrides={0: oai_error("badArgument")}, calls=calls)

    assert calls.arxiv == []
    assert count(session, Checkpoint) == 0


@pytest.mark.parametrize(
    ("failure", "error"),
    [
        (httpx.Response(500, text="Server Error"), httpx.HTTPError),
        (httpx.Response(404, text="Not Found"), httpx.HTTPError),
        (httpx.Response(200, text="<OAI-PMH><ListRecords>"), ET.ParseError),
    ],
    ids=["http-500", "http-404", "broken-xml"],
)
def test_4_http_or_xml_error_raises_and_keeps_the_previous_checkpoint(
    session: Session, failure: httpx.Response, error: type[Exception]
) -> None:
    calls = Calls()

    with pytest.raises(error):
        run(
            {"cs.AI": [[A], [B]], "cs.LG": [[C]]},
            categories=["cs.AI", "cs.LG"],
            overrides={1: failure},
            calls=calls,
        )

    # No resend and no later category.
    assert len(calls.oai) == 2
    assert set(records(session, "arxiv")) == {A}
    assert checkpoints(session) == {scope("cs.AI"): (token("cs.AI", 1), NOW)}


# ---------------------------------------------------------------- 5. pacing, 503


def test_5_sleeps_3s_before_every_arxiv_request_but_the_first(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = Calls()
    made = pacing(monkeypatch, calls)

    run(
        {"cs.AI": [[A, B], [C]], "cs.LG": [[A]]},
        categories=["cs.AI", "cs.LG", "cs.CL"],
        calls=calls,
    )

    # OAI, id_list, OAI, id_list, OAI (no new ID), OAI (noRecordsMatch).
    assert (len(calls.oai), len(calls.arxiv)) == (4, 2)
    assert made == [(3, n) for n in range(1, 6)]


@pytest.mark.parametrize(
    ("status", "headers", "wait"),
    [
        (503, {"Retry-After": "120"}, 120),
        (503, {}, 30),
        (503, {"Retry-After": "1"}, 3),
        (503, {"Retry-After": "Sun, 13 Dec 2026 15:00:00 GMT"}, 30),
        (429, {"Retry-After": "60"}, 60),
    ],
    ids=["retry-after-120", "no-header", "retry-after-1", "http-date", "429"],
)
def test_5_busy_answer_waits_then_resends_the_same_request(
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    headers: dict[str, str],
    wait: int,
) -> None:
    calls = Calls()
    made = pacing(monkeypatch, calls)

    assert (
        run(
            {"cs.AI": [[A]]},
            overrides={0: httpx.Response(status, headers=headers, text="Busy")},
            calls=calls,
        )
        == 1
    )

    assert [dict(r.url.params) for r in calls.oai] == [FIRST, FIRST]
    # The busy wait replaces the 3 s pause before the resend.
    assert made == [(wait, 1), (3, 2)]
    assert set(records(session, "arxiv")) == {A}


def test_5_busy_answer_on_a_token_request_resends_the_token(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = Calls()
    made = pacing(monkeypatch, calls)

    assert (
        run(
            {"cs.AI": [[A], [B]]},
            overrides={
                1: httpx.Response(503, headers={"Retry-After": "5"}, text="Busy")
            },
            calls=calls,
        )
        == 2
    )

    again = {"verb": "ListRecords", "resumptionToken": token("cs.AI", 1)}
    assert [dict(r.url.params) for r in calls.oai] == [FIRST, again, again]
    assert made == [(3, 1), (3, 2), (5, 3), (3, 4)]


def test_5_five_resends_are_allowed(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = Calls()
    made = pacing(monkeypatch, calls)

    assert (
        run(
            {"cs.AI": [[A]]},
            overrides={n: httpx.Response(503, text="Busy") for n in range(5)},
            calls=calls,
        )
        == 1
    )

    assert len(calls.oai) == 6
    assert made == [(30, n) for n in range(1, 6)] + [(3, 6)]


def test_5_sixth_busy_answer_raises_and_writes_nothing(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = Calls()
    made = pacing(monkeypatch, calls)

    with pytest.raises(httpx.HTTPStatusError):
        run(
            {"cs.AI": [[A]]},
            overrides={n: httpx.Response(503, text="Busy") for n in range(6)},
            calls=calls,
        )

    assert len(calls.oai) == 6
    assert made == [(30, n) for n in range(1, 6)]
    assert calls.arxiv == []
    assert records(session, "arxiv") == {}
    assert count(session, Checkpoint) == 0


# ---------------------------------------------------------------- 6. flow


@contextmanager
def _client(events: list[Any], name: str) -> Iterator[str]:
    yield name
    events.append(f"close {name}")


@pytest.mark.parametrize(
    ("categories", "expected"),
    [(None, list(CATEGORIES)), (["cs.SE"], ["cs.SE"])],
    ids=["default-categories", "chosen-categories"],
)
def test_6_flow_backfills_then_refreshes_after_its_clients_close(
    monkeypatch: pytest.MonkeyPatch,
    categories: list[str] | None,
    expected: list[str],
) -> None:
    events: list[Any] = []
    monkeypatch.setattr(arxiv, "make_oai_client", lambda: _client(events, "oai"))
    monkeypatch.setattr(arxiv, "make_client", lambda: _client(events, "arxiv"))
    monkeypatch.setattr(
        flows.github, "make_client", lambda *a, **k: _client(events, "github")
    )

    def backfill(
        oai_client: Any,
        arxiv_client: Any,
        github_client: Any,
        from_date: date,
        until_date: date,
        categories: Sequence[str],
        seen_at: datetime,
    ) -> int:
        events.append(
            (
                "backfill",
                oai_client,
                arxiv_client,
                github_client,
                from_date,
                until_date,
                list(categories),
            )
        )
        assert seen_at.tzinfo is UTC
        return 7

    monkeypatch.setattr(arxiv, "backfill", backfill)
    monkeypatch.setattr(flows.trending, "refresh", lambda: events.append("refresh"))

    assert flows.arxiv_backfill.fn(FROM, UNTIL, categories) == 7

    assert flows.arxiv_backfill.name == "arxiv-backfill"
    assert events[0] == ("backfill", "oai", "arxiv", "github", FROM, UNTIL, expected)
    assert sorted(events[1:4]) == ["close arxiv", "close github", "close oai"]
    assert events[4:] == ["refresh"]
