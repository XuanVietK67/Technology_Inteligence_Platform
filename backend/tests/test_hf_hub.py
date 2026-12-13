"""HF Hub models/datasets collector: top lists, arxiv: tags, cites (issue #22)."""

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_arxiv import warnings
from test_huggingface import (
    ARXIV_BASE,
    HF_BASE,
    Calls,
    arxiv_handler,
    count,
    document,
    entry,
    github_handler,
    ids,
    record,
    records,
    relations,
    seed,
)

from techintel import arxiv, db, flows, hf_hub, huggingface
from techintel.api.main import app
from techintel.models import Document, DocumentRelation, MetricSnapshot, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

NOW = datetime(2026, 6, 10, 2, 0, tzinfo=UTC)
LATER = NOW + timedelta(days=1)
CREATED = "2026-05-01T08:22:59.000Z"
TOP = {"direction": "-1", "limit": "1000"}

Hub = dict[tuple[str, str], Any]
Handler = Callable[[httpx.Request], httpx.Response]


# ---------------------------------------------------------------- helpers


def oid(n: int) -> str:
    """A 24-hex HF ObjectId."""
    return f"{n:024x}"


def model(
    n: int,
    name: str | None = None,
    *,
    likes: Any = 10,
    downloads: Any = 100,
    tags: Any = (),
    created: Any = CREATED,
    **extra: Any,
) -> dict[str, Any]:
    """One /api/models item shaped like the real API; a field set to None drops it."""
    name = name or f"owner/model-{n}"
    item: dict[str, Any] = {
        "_id": oid(n),
        "id": name,
        "likes": likes,
        "private": False,
        "pipeline_tag": "text-generation",
        "library_name": "transformers",
        "tags": list(tags) if isinstance(tags, list | tuple) else tags,
        "downloads": downloads,
        "createdAt": created,
        "modelId": name,
    }
    item.update(extra)
    return {key: value for key, value in item.items() if value is not None}


def dataset(
    n: int,
    name: str | None = None,
    *,
    likes: Any = 5,
    downloads: Any = 50,
    tags: Any = (),
    description: Any = "A dataset.",
    created: Any = CREATED,
    **extra: Any,
) -> dict[str, Any]:
    """One /api/datasets item shaped like the real API."""
    name = name or f"org/data-{n}"
    item: dict[str, Any] = {
        "_id": oid(n),
        "id": name,
        "author": name.split("/")[0],
        "sha": "0" * 40,
        "lastModified": created,
        "private": False,
        "gated": False,
        "disabled": False,
        "likes": likes,
        "downloads": downloads,
        "tags": list(tags) if isinstance(tags, list | tuple) else tags,
        "createdAt": created,
        "key": "",
        "description": description,
    }
    item.update(extra)
    return {key: value for key, value in item.items() if value is not None}


def mkey(n: int) -> str:
    return f"hf_model:{oid(n)}"


def dkey(n: int) -> str:
    return f"hf_dataset:{oid(n)}"


def hub_handler(hub: Hub, requests: list[httpx.Request]) -> Handler:
    """hub[(kind, sort or filter)] is a list (200) or a Response; missing → []."""

    def handler(request: httpx.Request) -> httpx.Response:
        kind = request.url.path.removeprefix("/api/")
        assert kind in ("models", "datasets"), request.url.path
        requests.append(request)
        params = request.url.params
        if "cursor" in params:
            return httpx.Response(200, json=[])
        answer = hub.get((kind, params.get("filter") or params["sort"]), [])
        if isinstance(answer, httpx.Response):
            return answer
        headers = {}
        if "filter" not in params:
            headers["Link"] = (
                f'<{HF_BASE}/{kind}?sort={params["sort"]}&cursor=abc>; rel="next"'
            )
        return httpx.Response(200, json=answer, headers=headers)

    return handler


def run(
    hub: Hub,
    *,
    seen_at: datetime = NOW,
    entries: dict[str, str] | None = None,
    arxiv_responses: list[httpx.Response] | None = None,
    calls: Calls | None = None,
) -> int:
    calls = calls if calls is not None else Calls()
    return hf_hub.collect(
        httpx.Client(
            base_url=HF_BASE, transport=httpx.MockTransport(hub_handler(hub, calls.hf))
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
            transport=httpx.MockTransport(github_handler({}, calls.github)),
            follow_redirects=True,
        ),
        seen_at,
    )


def asked(calls: Calls) -> list[tuple[str, dict[str, str]]]:
    return [(r.url.path, dict(r.url.params)) for r in calls.hf]


def tracking(session: Session, source: str) -> dict[str, tuple[Any, Any]]:
    """external_id → (tracking_started_at, tracking_stopped_at)."""
    rows = session.execute(
        select(
            SourceRecord.external_id,
            SourceRecord.tracking_started_at,
            SourceRecord.tracking_stopped_at,
        ).where(SourceRecord.source == source)
    ).all()
    return {row.external_id: (row[1], row[2]) for row in rows}


@pytest.fixture
def session() -> Iterator[Session]:
    with db.SessionLocal() as s:
        yield s


@pytest.fixture(autouse=True)
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    calls: list[float] = []
    monkeypatch.setattr(time, "sleep", calls.append)
    return calls


# ---------------------------------------------------------------- R1 top lists


def test_1_four_top_requests_in_order_without_following_link(
    session: Session,
) -> None:
    calls = Calls()

    assert run({}, calls=calls) == 0

    assert asked(calls) == [
        ("/api/models", {"sort": "likes", **TOP}),
        ("/api/models", {"sort": "downloads", **TOP}),
        ("/api/datasets", {"sort": "likes", **TOP}),
        ("/api/datasets", {"sort": "downloads", **TOP}),
    ]


# ---------------------------------------------------------------- R2 arxiv: lookup


def test_2_each_tracked_hf_paper_asks_top_five_models_then_datasets(
    session: Session,
) -> None:
    seed(session, "hf_daily_papers", "2602.00002", {})
    seed(session, "hf_daily_papers", "2601.00001", {})
    seed(session, "hf_daily_papers", "2603.00003", {}, stopped_at=NOW - timedelta(1))
    seed(session, "arxiv", "2604.00004", {})
    calls = Calls()

    run({}, calls=calls)

    def by_paper(path: str, pid: str) -> tuple[str, dict[str, str]]:
        return path, {
            "filter": f"arxiv:{pid}",
            "sort": "likes",
            "direction": "-1",
            "limit": "5",
        }

    assert asked(calls)[4:] == [
        by_paper("/api/models", "2601.00001"),
        by_paper("/api/datasets", "2601.00001"),
        by_paper("/api/models", "2602.00002"),
        by_paper("/api/datasets", "2602.00002"),
    ]


# ---------------------------------------------------------------- R3 pacing, errors


def test_3_sleeps_one_second_before_every_hf_request_but_the_first(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(session, "hf_daily_papers", "2601.00001", {})
    seed(session, "hf_daily_papers", "2602.00002", {})
    calls = Calls()
    made: list[tuple[float, int]] = []
    monkeypatch.setattr(time, "sleep", lambda s: made.append((s, len(calls.hf))))

    run({}, calls=calls)

    assert len(calls.hf) == 8
    assert made == [(1, n) for n in range(1, 8)]


def test_3_http_error_on_the_last_hf_request_writes_nothing(
    session: Session,
) -> None:
    seed(session, "hf_daily_papers", "2601.00001", {})
    run({("models", "likes"): [model(1)]})
    before = (count(session, Document), count(session, SourceRecord))
    calls = Calls()

    with pytest.raises(httpx.HTTPStatusError):
        run(
            {
                ("models", "likes"): [model(2, tags=["arxiv:2401.12345"])],
                ("datasets", "arxiv:2601.00001"): httpx.Response(500),
            },
            seen_at=LATER,
            calls=calls,
        )

    assert asked(calls)[-1][1]["filter"] == "arxiv:2601.00001"
    assert (count(session, Document), count(session, SourceRecord)) == before
    assert document(session, mkey(2)) is None
    old = record(session, "hf_hub", f"model:{oid(1)}")
    assert old.tracking_stopped_at is None
    assert old.last_seen_at == NOW
    assert calls.arxiv == []
    assert calls.github == []


def test_3_json_that_is_not_a_list_raises(session: Session) -> None:
    with pytest.raises(ValueError):
        run(
            {
                ("models", "likes"): [model(1)],
                ("datasets", "downloads"): httpx.Response(200, json={"error": "x"}),
            }
        )

    assert records(session, "hf_hub") == {}


# ---------------------------------------------------------------- R4 items, dedup


def test_4_invalid_items_are_skipped_with_a_warning(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    hub: Hub = {
        ("models", "likes"): [
            model(1),
            {"id": "owner/no-object-id"},
            {"_id": oid(3)},
            {"_id": oid(4), "id": ""},
            "not a dict",
        ]
    }

    with caplog.at_level(logging.WARNING):
        assert run(hub) == 1

    assert set(records(session, "hf_hub")) == {f"model:{oid(1)}"}
    assert len(warnings(caplog)) == 4


def test_4_duplicates_keep_the_first_seen_item(session: Session) -> None:
    seed(session, "hf_daily_papers", "2601.00001", {})
    first = model(1, pipeline_tag="first")
    first_dataset = dataset(1, sha="1" * 40)
    hub: Hub = {
        ("models", "likes"): [first],
        ("models", "downloads"): [model(1, pipeline_tag="second"), model(2)],
        ("datasets", "likes"): [first_dataset],
        ("datasets", "downloads"): [dataset(1, sha="2" * 40)],
        ("models", "arxiv:2601.00001"): [model(1, pipeline_tag="third"), model(3)],
        ("datasets", "arxiv:2601.00001"): [dataset(1, sha="3" * 40)],
    }

    assert run(hub) == 4

    recs = records(session, "hf_hub")
    assert set(recs) == {
        f"model:{oid(1)}",
        f"model:{oid(2)}",
        f"model:{oid(3)}",
        f"dataset:{oid(1)}",
    }
    assert recs[f"model:{oid(1)}"].meta == first
    assert recs[f"dataset:{oid(1)}"].meta == first_dataset
    # The same ObjectId as a model and as a dataset is two documents.
    assert document(session, mkey(1)).id != document(session, dkey(1)).id


# ---------------------------------------------------------------- R5 mapping


def test_5_model_maps_to_document_and_record(session: Session) -> None:
    item = model(
        1,
        "Org/Model-X",
        likes=42,
        downloads=1234,
        tags=["transformers", "llm"],
        description="not used for models",
    )

    assert run({("models", "likes"): [item]}) == 1

    doc = document(session, mkey(1))
    assert doc.type == "model"
    assert doc.title == "Org/Model-X"
    assert doc.canonical_url == "https://huggingface.co/Org/Model-X"
    assert doc.description is None
    assert doc.topics == ["transformers", "llm"]
    assert doc.published_at == datetime(2026, 5, 1, 8, 22, 59, tzinfo=UTC)
    rec = record(session, "hf_hub", f"model:{oid(1)}")
    assert rec.document_id == doc.id
    assert rec.source_url == "https://huggingface.co/Org/Model-X"
    assert rec.meta == item
    assert rec.metrics == {"likes": 42, "downloads": 1234}
    assert rec.last_seen_at == NOW
    assert rec.tracking_stopped_at is None


def test_5_dataset_maps_to_document_and_record(session: Session) -> None:
    item = dataset(
        1,
        "org/data",
        likes=7,
        downloads=99,
        tags=["code"],
        description="  Line one\n\n\tline   two  ",
    )

    assert run({("datasets", "downloads"): [item]}) == 1

    doc = document(session, dkey(1))
    assert doc.type == "dataset"
    assert doc.title == "org/data"
    assert doc.canonical_url == "https://huggingface.co/datasets/org/data"
    assert doc.description == "Line one line two"
    assert doc.topics == ["code"]
    assert doc.published_at == datetime(2026, 5, 1, 8, 22, 59, tzinfo=UTC)
    rec = record(session, "hf_hub", f"dataset:{oid(1)}")
    assert rec.document_id == doc.id
    assert rec.source_url == "https://huggingface.co/datasets/org/data"
    assert rec.meta == item
    assert rec.metrics == {"likes": 7, "downloads": 99}


def test_5_blank_missing_or_odd_description_is_none(session: Session) -> None:
    run(
        {
            ("datasets", "likes"): [
                dataset(1, description=" \n\t "),
                dataset(2, description=None),
                dataset(3, description=123),
            ]
        }
    )

    assert [document(session, dkey(n)).description for n in (1, 2, 3)] == [None] * 3


def test_5_missing_or_bad_created_at_leaves_published_at_none(
    session: Session,
) -> None:
    run(
        {
            ("models", "likes"): [
                model(1, created=None),
                model(2, created="not a date"),
                model(3, created=20260501),
            ]
        }
    )

    assert [document(session, mkey(n)).published_at for n in (1, 2, 3)] == [None] * 3


def test_5_missing_bool_or_non_int_metrics_count_zero(session: Session) -> None:
    run(
        {
            ("models", "likes"): [
                model(1, likes=None, downloads=None),
                model(2, likes=True, downloads=False),
                model(3, likes="12", downloads=3.5),
            ]
        }
    )

    zero = {"likes": 0, "downloads": 0}
    recs = records(session, "hf_hub")
    assert [recs[f"model:{oid(n)}"].metrics for n in (1, 2, 3)] == [zero] * 3


def test_5_renamed_item_keeps_its_document_and_record(session: Session) -> None:
    run({("models", "likes"): [model(1, "old/name", tags=["old"])]})
    first = document(session, mkey(1))

    run(
        {("models", "likes"): [model(1, "new/name", tags=["new"])]},
        seen_at=LATER,
    )

    doc = document(session, mkey(1))
    assert doc.id == first.id
    assert doc.title == "new/name"
    assert doc.canonical_url == "https://huggingface.co/new/name"
    assert doc.topics == ["new"]
    assert set(records(session, "hf_hub")) == {f"model:{oid(1)}"}
    assert count(session, Document) == 1


# ---------------------------------------------------------------- R6 topics


def test_6_topics_drop_system_tags_and_platform_flags(session: Session) -> None:
    tags = [
        "Transformers",
        "arxiv:2501.12948",
        "license:mit",
        "region:us",
        "base_model:meta/llama",
        "base_model:finetune:meta/llama",
        "language:en",
        "deploy:azure",
        "endpoints_compatible",
        "Text-Generation-Inference",
        " autotrain_compatible ",
        "text-embeddings-inference",
        "eval-results",
        "model-index",
        "custom_code",
        42,
        None,
        "llm",
        "transformers",
    ]

    run({("models", "likes"): [model(1, tags=tags)]})

    assert document(session, mkey(1)).topics == ["transformers", "llm"]


def test_6_dataset_tags_keep_plain_topics_only(session: Session) -> None:
    tags = [
        "task_categories:text-generation",
        "size_categories:1K<n<10K",
        "format:parquet",
        "modality:text",
        "library:datasets",
        "doi:10.57967/hf/1",
        "code",
        "Reasoning",
    ]

    run(
        {
            ("datasets", "likes"): [
                dataset(1, tags=tags),
                dataset(2, tags="code"),
                dataset(3, tags=None),
            ]
        }
    )

    assert document(session, dkey(1)).topics == ["code", "reasoning"]
    assert document(session, dkey(2)).topics == []
    assert document(session, dkey(3)).topics == []


# ---------------------------------------------------------------- R7 cites


def test_7_missing_cited_papers_are_fetched_once_and_related(
    session: Session,
) -> None:
    calls = Calls()
    hub: Hub = {
        ("models", "likes"): [
            model(1, tags=["arxiv:2501.12948", "arxiv:1706.03762", "arxiv:2501.12948"])
        ],
        ("datasets", "likes"): [
            dataset(2, tags=["arxiv:1706.03762", "arxiv:2401.12345"])
        ],
    }

    run(hub, calls=calls)

    assert [ids(r) for r in calls.arxiv] == [["2501.12948", "1706.03762", "2401.12345"]]
    assert record(session, "arxiv", "2501.12948") is not None
    m = record(session, "hf_hub", f"model:{oid(1)}").id
    d = record(session, "hf_hub", f"dataset:{oid(2)}").id
    assert relations(session) == {
        (mkey(1), "arxiv:2501.12948", "cites", 1.0, m),
        (mkey(1), "arxiv:1706.03762", "cites", 1.0, m),
        (dkey(2), "arxiv:1706.03762", "cites", 1.0, d),
        (dkey(2), "arxiv:2401.12345", "cites", 1.0, d),
    }


def test_7_papers_with_an_arxiv_record_are_not_fetched(session: Session) -> None:
    seed(session, "arxiv", "2501.12948", {})
    # Known only from HF Daily Papers: still looked up on arXiv.
    seed(session, "hf_daily_papers", "1706.03762", {})
    calls = Calls()

    run(
        {
            ("models", "likes"): [
                model(1, tags=["arxiv:2501.12948", "arxiv:1706.03762"])
            ]
        },
        calls=calls,
    )

    assert [ids(r) for r in calls.arxiv] == [["1706.03762"]]
    m = record(session, "hf_hub", f"model:{oid(1)}").id
    assert relations(session) == {
        (mkey(1), "arxiv:2501.12948", "cites", 1.0, m),
        (mkey(1), "arxiv:1706.03762", "cites", 1.0, m),
    }


def test_7_paper_missing_on_arxiv_is_related_on_a_later_run(
    session: Session,
) -> None:
    hub: Hub = {
        ("models", "likes"): [model(1, tags=["arxiv:2501.12948", "arxiv:1706.03762"])]
    }

    run(hub, entries={"2501.12948": entry("2501.12948")})

    m = record(session, "hf_hub", f"model:{oid(1)}").id
    assert relations(session) == {(mkey(1), "arxiv:2501.12948", "cites", 1.0, m)}

    calls = Calls()
    run(hub, seen_at=LATER, calls=calls)

    assert [ids(r) for r in calls.arxiv] == [["1706.03762"]]
    assert relations(session) == {
        (mkey(1), "arxiv:2501.12948", "cites", 1.0, m),
        (mkey(1), "arxiv:1706.03762", "cites", 1.0, m),
    }


def test_7_arxiv_failure_keeps_the_hf_records_and_does_not_raise(
    session: Session,
) -> None:
    hub: Hub = {("models", "likes"): [model(1, tags=["arxiv:2501.12948"])]}

    assert run(hub, arxiv_responses=[httpx.Response(500)]) == 1

    assert set(records(session, "hf_hub")) == {f"model:{oid(1)}"}
    assert relations(session) == set()


def test_7_version_is_dropped_and_old_style_ids_are_ignored_silently(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    calls = Calls()
    tags = ["arxiv:2401.12345v2", "arxiv:hep-th/9901001", "arxiv:2401.12345", "arxiv:"]

    with caplog.at_level(logging.WARNING):
        run({("models", "likes"): [model(1, tags=tags)]}, calls=calls)

    assert [ids(r) for r in calls.arxiv] == [["2401.12345"]]
    m = record(session, "hf_hub", f"model:{oid(1)}").id
    assert relations(session) == {(mkey(1), "arxiv:2401.12345", "cites", 1.0, m)}
    assert warnings(caplog) == []


def test_7_relation_stays_when_the_tag_is_removed(session: Session) -> None:
    run({("models", "likes"): [model(1, tags=["arxiv:2401.12345"])]})
    before = relations(session)

    run({("models", "likes"): [model(1, tags=[])]}, seen_at=LATER)

    assert len(before) == 1
    assert relations(session) == before


# ---------------------------------------------------------------- R8 tracking


def test_8_items_leaving_the_lists_stop_and_returning_items_resume(
    session: Session,
) -> None:
    seed(session, "hf_daily_papers", "2601.00001", {})
    seed(session, "hackernews", "77", {"id": 77}, key="url:https://example.com")
    others = (tracking(session, "hf_daily_papers"), tracking(session, "hackernews"))
    run(
        {
            ("models", "likes"): [model(1), model(2)],
            ("datasets", "likes"): [dataset(3)],
        }
    )
    started = {
        external_id: started_at
        for external_id, (started_at, _) in tracking(session, "hf_hub").items()
    }

    run({("models", "likes"): [model(1)]}, seen_at=LATER)

    stopped = {
        external_id: stopped_at
        for external_id, (_, stopped_at) in tracking(session, "hf_hub").items()
    }
    assert stopped == {
        f"model:{oid(1)}": None,
        f"model:{oid(2)}": LATER,
        f"dataset:{oid(3)}": LATER,
    }

    run({("models", "likes"): [model(1), model(2)]}, seen_at=LATER + timedelta(1))

    after = tracking(session, "hf_hub")
    assert {key: value[1] for key, value in after.items()} == {
        f"model:{oid(1)}": None,
        f"model:{oid(2)}": None,
        f"dataset:{oid(3)}": LATER,
    }
    assert {key: value[0] for key, value in after.items()} == started
    assert (
        tracking(session, "hf_daily_papers"),
        tracking(session, "hackernews"),
    ) == others


# ---------------------------------------------------------------- R4 rerun


def test_4_rerun_with_the_same_data_creates_no_duplicates(session: Session) -> None:
    seed(session, "hf_daily_papers", "2602.00002", {})
    same = model(1, likes=10, tags=["arxiv:2401.12345"])
    hub: Hub = {
        ("models", "likes"): [same],
        ("models", "downloads"): [same, model(2)],
        ("datasets", "likes"): [dataset(3, tags=["arxiv:2401.12345"])],
        ("models", "arxiv:2602.00002"): [model(4, tags=["arxiv:2602.00002"])],
        ("datasets", "arxiv:2602.00002"): [dataset(3, tags=["arxiv:2401.12345"])],
    }

    def totals() -> tuple[int, ...]:
        return tuple(
            count(session, table)
            for table in (Document, SourceRecord, DocumentRelation, MetricSnapshot)
        )

    assert run(hub) == 4
    first = totals()
    assert first[2] == 3  # cites: model 1, dataset 3, model 4
    calls = Calls()

    assert run(hub, seen_at=LATER, calls=calls) == 4

    assert totals() == first
    assert calls.arxiv == []

    hub[("models", "likes")] = [model(1, likes=11, tags=["arxiv:2401.12345"])]
    run(hub, seen_at=LATER + timedelta(1))

    rec = record(session, "hf_hub", f"model:{oid(1)}").id
    assert session.scalars(
        select(MetricSnapshot.metric_name)
        .where(MetricSnapshot.source_record_id == rec)
        .order_by(MetricSnapshot.collected_at, MetricSnapshot.metric_name)
    ).all() == ["downloads", "likes", "likes"]


# ---------------------------------------------------------------- R9 CHECKs


def test_9_checks_accept_hf_values_and_still_reject_unknown_ones(
    session: Session,
) -> None:
    upsert(
        session,
        DocumentIn("hf_model:x", "model", "m", "https://huggingface.co/m"),
        RecordIn("hf_hub", "model:x", "https://huggingface.co/m", {}, {}),
        NOW,
    )
    upsert(
        session,
        DocumentIn("hf_dataset:x", "dataset", "d", "https://huggingface.co/datasets/d"),
        RecordIn("hf_hub", "dataset:x", "https://huggingface.co/datasets/d", {}, {}),
        NOW,
    )
    model_id = document(session, "hf_model:x").id
    dataset_id = document(session, "hf_dataset:x").id
    session.execute(
        insert(DocumentRelation).values(
            from_document_id=model_id,
            to_document_id=dataset_id,
            relation_type="cites",
            confidence=1.0,
        )
    )
    session.commit()

    for doc_type, source in (("space", "hf_hub"), ("model", "hf_spaces")):
        with pytest.raises(IntegrityError), session.begin_nested():
            upsert(
                session,
                DocumentIn(f"bad:{doc_type}:{source}", doc_type, "t", "https://x"),
                RecordIn(source, f"bad:{doc_type}", "https://x", {}, {}),
                NOW,
            )
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(
            insert(DocumentRelation).values(
                from_document_id=dataset_id,
                to_document_id=model_id,
                relation_type="mentions",
                confidence=1.0,
            )
        )


# ---------------------------------------------------------------- R10 API


def test_10_api_filters_hf_hub_and_shows_cites_both_ways(session: Session) -> None:
    run(
        {
            ("models", "likes"): [model(1, tags=["arxiv:2401.12345"])],
            ("datasets", "likes"): [dataset(2)],
        }
    )
    model_id = document(session, mkey(1)).id
    dataset_id = document(session, dkey(2)).id
    paper_id = document(session, "arxiv:2401.12345").id

    with TestClient(app) as client:
        listed = client.get("/documents", params={"source": "hf_hub"})
        model_detail = client.get(f"/documents/{model_id}")
        paper_detail = client.get(f"/documents/{paper_id}")
        trending = client.get("/trending", params={"source": "hf_hub"})

    assert listed.status_code == 200, listed.text
    items = {item["id"]: item for item in listed.json()["items"]}
    assert set(items) == {model_id, dataset_id}
    assert items[model_id]["type"] == "model"
    assert items[dataset_id]["type"] == "dataset"
    assert items[model_id]["sources"] == ["hf_hub"]

    assert model_detail.status_code == 200, model_detail.text
    body = model_detail.json()
    assert [r["source"] for r in body["records"]] == ["hf_hub"]
    assert [
        (r["relation_type"], r["direction"], r["confidence"], r["document"]["id"])
        for r in body["relations"]
    ] == [("cites", "outgoing", 1.0, paper_id)]

    assert paper_detail.status_code == 200, paper_detail.text
    assert [
        (r["relation_type"], r["direction"], r["document"]["id"])
        for r in paper_detail.json()["relations"]
    ] == [("cites", "incoming", model_id)]

    assert trending.status_code == 200, trending.text


# ---------------------------------------------------------------- R11 flow


@contextmanager
def _client(events: list[Any], name: str) -> Iterator[str]:
    yield name
    events.append(f"close {name}")


def test_11_flow_collects_then_refreshes_after_its_clients_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[Any] = []
    monkeypatch.setattr(huggingface, "make_client", lambda: _client(events, "hf"))
    monkeypatch.setattr(arxiv, "make_client", lambda: _client(events, "arxiv"))
    monkeypatch.setattr(
        flows.github, "make_client", lambda *a, **k: _client(events, "github")
    )

    def collect(
        hf_client: Any, arxiv_client: Any, github_client: Any, seen_at: datetime
    ) -> int:
        events.append(("collect", hf_client, arxiv_client, github_client))
        assert seen_at.tzinfo is UTC
        assert abs(datetime.now(UTC) - seen_at) < timedelta(minutes=1)
        return 7

    monkeypatch.setattr(hf_hub, "collect", collect)
    monkeypatch.setattr(flows.trending, "refresh", lambda: events.append("refresh"))

    assert flows.hf_hub_collect.fn() == 7

    assert events[0] == ("collect", "hf", "arxiv", "github")
    assert sorted(events[1:4]) == ["close arxiv", "close github", "close hf"]
    assert events[4:] == ["refresh"]
