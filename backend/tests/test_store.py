"""Upsert behaviour against a real Postgres session (rolled back per test)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from techintel import db
from techintel.models import Checkpoint, Document, MetricSnapshot, SourceRecord
from techintel.store import DocumentIn, RecordIn, save_checkpoint, upsert

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
T1 = T0 + timedelta(hours=1)
T2 = T0 + timedelta(hours=2)


def _doc(**overrides: object) -> DocumentIn:
    fields: dict[str, object] = {
        "canonical_key": "github:1",
        "type": "repo",
        "title": "Hello",
        "canonical_url": "https://github.com/octocat/hello",
    }
    fields.update(overrides)
    return DocumentIn(**fields)  # type: ignore[arg-type]


def _rec(**overrides: object) -> RecordIn:
    fields: dict[str, object] = {
        "source": "github",
        "external_id": "1",
        "source_url": "https://github.com/octocat/hello",
        "metadata": {},
        "metrics": {"stars": 10},
    }
    fields.update(overrides)
    return RecordIn(**fields)  # type: ignore[arg-type]


@pytest.fixture
def session() -> Session:
    return db.SessionLocal()


def _count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def _document(session: Session, key: str = "github:1") -> Document:
    session.expire_all()
    return session.execute(
        select(Document).where(Document.canonical_key == key)
    ).scalar_one()


def _record(session: Session, record_id: int) -> SourceRecord:
    session.expire_all()
    return session.execute(
        select(SourceRecord).where(SourceRecord.id == record_id)
    ).scalar_one()


def test_upsert_twice_creates_no_duplicates(session: Session) -> None:
    first_id = upsert(session, _doc(), _rec(), T0)
    snapshots = _count(session, MetricSnapshot)
    updated_at = _document(session).updated_at

    second_id = upsert(session, _doc(), _rec(), T1)

    assert second_id == first_id
    assert _count(session, Document) == 1
    assert _count(session, SourceRecord) == 1
    assert _count(session, MetricSnapshot) == snapshots
    assert _document(session).updated_at == updated_at


def test_two_sources_share_one_document(session: Session) -> None:
    doc = _doc(canonical_key="url:https://example.com/a", type="link")
    upsert(session, doc, _rec(source="hackernews", external_id="9"), T0)
    upsert(session, doc, _rec(source="arxiv", external_id="x"), T1)

    assert _count(session, Document) == 1
    assert _count(session, SourceRecord) == 2


def test_home_source_overwrites_fields(session: Session) -> None:
    upsert(
        session,
        _doc(title="Old", description="old", topics=["a"]),
        _rec(),
        T0,
    )
    upsert(
        session,
        _doc(title="New", description="new", topics=["B"]),
        _rec(),
        T1,
    )

    document = _document(session)
    assert document.title == "New"
    assert document.description == "new"
    assert document.topics == ["b"]


def test_other_source_does_not_overwrite_existing_fields(session: Session) -> None:
    upsert(
        session,
        _doc(title="Home", description="home", topics=["rust"]),
        _rec(),
        T0,
    )
    upsert(
        session,
        _doc(title="Other", description="other", topics=["go"]),
        _rec(source="hackernews", external_id="9"),
        T1,
    )

    document = _document(session)
    assert document.title == "Home"
    assert document.description == "home"
    assert document.topics == ["rust"]


def test_other_source_fills_empty_description_and_topics(session: Session) -> None:
    upsert(session, _doc(), _rec(), T0)
    upsert(
        session,
        _doc(title="Other", description="filled", topics=["go"]),
        _rec(source="hackernews", external_id="9"),
        T1,
    )

    document = _document(session)
    assert document.title == "Hello"
    assert document.description == "filled"
    assert document.topics == ["go"]


def test_late_home_source_upgrades_link_to_paper(session: Session) -> None:
    key = "arxiv:2401.12345"
    upsert(
        session,
        _doc(
            canonical_key=key,
            type="link",
            title="HN title",
            canonical_url="https://arxiv.org/abs/2401.12345",
        ),
        _rec(source="hackernews", external_id="9", metrics={"points": 5}),
        T0,
    )
    assert _document(session, key).type == "link"

    upsert(
        session,
        _doc(
            canonical_key=key,
            type="paper",
            title="Paper title",
            canonical_url="https://arxiv.org/abs/2401.12345",
        ),
        _rec(source="arxiv", external_id="2401.12345", metrics={}),
        T1,
    )

    document = _document(session, key)
    assert document.type == "paper"
    assert document.title == "Paper title"
    assert _count(session, Document) == 1


def test_first_upsert_snapshots_every_metric(session: Session) -> None:
    record_id = upsert(session, _doc(), _rec(metrics={"stars": 10, "forks": 2}), T0)

    rows = session.execute(
        select(MetricSnapshot.metric_name, MetricSnapshot.value).where(
            MetricSnapshot.source_record_id == record_id
        )
    ).all()
    assert sorted(rows) == [("forks", 2), ("stars", 10)]


def test_snapshot_uses_seen_at_as_collected_at(session: Session) -> None:
    record_id = upsert(session, _doc(), _rec(), T0)

    collected = session.execute(
        select(MetricSnapshot.collected_at).where(
            MetricSnapshot.source_record_id == record_id
        )
    ).scalar_one()
    assert collected == T0


def test_changed_metric_writes_exactly_one_snapshot(session: Session) -> None:
    upsert(session, _doc(), _rec(metrics={"stars": 10, "forks": 2}), T0)
    upsert(session, _doc(), _rec(metrics={"stars": 11, "forks": 2}), T1)

    assert _count(session, MetricSnapshot) == 3
    latest = session.execute(
        select(MetricSnapshot.metric_name, MetricSnapshot.value).where(
            MetricSnapshot.collected_at == T1
        )
    ).all()
    assert latest == [("stars", 11)]


def test_unchanged_metrics_write_no_snapshot(session: Session) -> None:
    upsert(session, _doc(), _rec(metrics={"stars": 10}), T0)
    upsert(session, _doc(), _rec(metrics={"stars": 10}), T1)

    assert _count(session, MetricSnapshot) == 1


def test_metric_missing_next_time_stays_in_metrics(session: Session) -> None:
    record_id = upsert(session, _doc(), _rec(metrics={"stars": 10, "forks": 2}), T0)
    upsert(session, _doc(), _rec(metrics={"stars": 12}), T1)

    assert _record(session, record_id).metrics == {"stars": 12, "forks": 2}


def test_new_metric_on_existing_record_is_snapshotted(session: Session) -> None:
    upsert(session, _doc(), _rec(metrics={"stars": 10}), T0)
    upsert(session, _doc(), _rec(metrics={"stars": 10, "forks": 3}), T1)

    assert _count(session, MetricSnapshot) == 2


def test_first_seen_kept_and_last_seen_updated(session: Session) -> None:
    record_id = upsert(session, _doc(), _rec(), T0)
    upsert(session, _doc(), _rec(), T2)

    record = _record(session, record_id)
    assert record.first_seen_at == T0
    assert record.last_seen_at == T2


def test_upsert_does_not_clear_tracking_stopped_at(session: Session) -> None:
    record_id = upsert(session, _doc(), _rec(), T0)
    session.execute(
        text("UPDATE source_records SET tracking_stopped_at = :t WHERE id = :i"),
        {"t": T1, "i": record_id},
    )

    upsert(session, _doc(), _rec(), T2)

    assert _record(session, record_id).tracking_stopped_at == T1


def test_topics_are_lowercased_trimmed_and_deduplicated(session: Session) -> None:
    upsert(session, _doc(topics=[" Rust ", "rust", "WASM", "Rust", "  "]), _rec(), T0)

    topics = _document(session).topics
    assert topics[:2] == ["rust", "wasm"]
    assert len(topics) == len(set(topics))


def test_search_vector_matches_title_word(session: Session) -> None:
    upsert(session, _doc(title="Fast databases"), _rec(), T0)

    matched = session.scalar(
        select(Document.id).where(
            Document.search_vector.op("@@")(func.plainto_tsquery("english", "database"))
        )
    )
    assert matched is not None


def test_invalid_document_type_is_rejected(session: Session) -> None:
    with pytest.raises(IntegrityError):
        with session.begin_nested():
            upsert(session, _doc(type="bogus"), _rec(), T0)


# ---------------------------------------------------------------- R1 checkpoints


def _checkpoint(
    session: Session, scope: str = "rss:cs.AI", source: str = "arxiv"
) -> Checkpoint | None:
    session.expire_all()
    return session.get(Checkpoint, (source, scope))


def test_1_checkpoint_is_saved_and_read_by_primary_key(session: Session) -> None:
    save_checkpoint(session, "arxiv", "rss:cs.AI", "2026-12-14", T0)
    session.commit()

    checkpoint = _checkpoint(session)
    assert checkpoint is not None
    assert (
        checkpoint.source,
        checkpoint.scope,
        checkpoint.cursor,
        checkpoint.last_success_at,
    ) == ("arxiv", "rss:cs.AI", "2026-12-14", T0)


def test_1_second_save_overwrites_cursor_and_last_success_at(session: Session) -> None:
    save_checkpoint(session, "arxiv", "rss:cs.AI", "2026-12-14", T0)
    session.commit()
    save_checkpoint(session, "arxiv", "rss:cs.AI", "2026-12-15", T1)
    session.commit()

    checkpoint = _checkpoint(session)
    assert checkpoint is not None
    assert (checkpoint.cursor, checkpoint.last_success_at) == ("2026-12-15", T1)
    assert _count(session, Checkpoint) == 1


def test_1_cursor_may_be_none_and_overwrites_to_none(session: Session) -> None:
    save_checkpoint(session, "arxiv", "rss:cs.AI", None, T0)
    session.commit()
    first = _checkpoint(session)
    assert first is not None
    assert (first.cursor, first.last_success_at) == (None, T0)

    save_checkpoint(session, "arxiv", "rss:cs.AI", "2026-12-14", T1)
    save_checkpoint(session, "arxiv", "rss:cs.AI", None, T2)
    session.commit()
    last = _checkpoint(session)
    assert last is not None
    assert (last.cursor, last.last_success_at) == (None, T2)


def test_1_each_source_and_scope_pair_is_its_own_row(session: Session) -> None:
    save_checkpoint(session, "arxiv", "rss:cs.AI", "a", T0)
    save_checkpoint(session, "arxiv", "rss:cs.LG", "b", T1)
    # No CHECK on source: a source with no source_records rows is accepted.
    save_checkpoint(session, "gharchive", "rss:cs.AI", "c", T2)
    session.commit()

    assert _count(session, Checkpoint) == 3
    rows = {
        (source, scope): (
            (checkpoint := _checkpoint(session, scope, source)) is not None
            and (checkpoint.cursor, checkpoint.last_success_at)
        )
        for source, scope in (
            ("arxiv", "rss:cs.AI"),
            ("arxiv", "rss:cs.LG"),
            ("gharchive", "rss:cs.AI"),
        )
    }
    assert rows == {
        ("arxiv", "rss:cs.AI"): ("a", T0),
        ("arxiv", "rss:cs.LG"): ("b", T1),
        ("gharchive", "rss:cs.AI"): ("c", T2),
    }


def test_1_save_checkpoint_leaves_the_commit_to_the_caller(session: Session) -> None:
    save_checkpoint(session, "arxiv", "rss:cs.AI", "2026-12-14", T0)
    session.rollback()

    assert _checkpoint(session) is None
