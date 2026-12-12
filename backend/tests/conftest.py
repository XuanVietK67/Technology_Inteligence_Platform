"""Real Postgres fixtures with a database-name guard and rollback isolation."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import sessionmaker

from techintel import db
from techintel.config import Settings


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    url = Settings().test_database_url
    if not url:
        raise pytest.UsageError("TEST_DATABASE_URL must be set to a Postgres test DB")
    parsed = make_url(url)
    if (
        parsed.get_backend_name() != "postgresql"
        or not parsed.database
        or not parsed.database.endswith("_test")
    ):
        raise pytest.UsageError(
            "TEST_DATABASE_URL must name a Postgres DB ending _test"
        )

    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
            config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def isolated_database(
    test_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    with test_engine.connect() as connection:
        transaction = connection.begin()
        monkeypatch.setattr(
            db,
            "SessionLocal",
            sessionmaker(bind=connection, join_transaction_mode="create_savepoint"),
        )
        try:
            yield
        finally:
            transaction.rollback()
