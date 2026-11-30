from datetime import datetime, timezone
import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.schema import CreateSchema, DropSchema
from backend.app.config import Settings
from backend.app.database import Database, postgres_url
from backend.app.domain import Ledger
from backend.app.main import create_app
from backend.app.providers.client import ProviderError


PG_TEST_URL = os.getenv("VOICELEDGER_TEST_DATABASE_URL")


class UnavailableModels:
    async def capabilities(self):
        return {
            "integrations": {
                key: {"provider": "local", "state": "initializing"}
                for key in ("stt", "nlu", "tts")
            },
            "local": {"state": "initializing"},
        }

    async def interpret(self, *args):
        raise ProviderError()


@pytest.fixture(params=["sqlite", "postgresql"] if PG_TEST_URL else ["sqlite"])
def database_options(request, tmp_path):
    sqlite_path = str(tmp_path / "ledger.sqlite3")
    if request.param == "sqlite":
        yield {"database_path": sqlite_path}
        return

    # Use a fresh schema in the dedicated test database for each case.
    schema = "voiceledger_test_" + uuid4().hex
    admin = Database(sqlite_path, PG_TEST_URL)
    try:
        with admin.engine.begin() as connection:
            connection.execute(CreateSchema(schema))
        url = postgres_url(PG_TEST_URL).update_query_dict(
            {"options": f"-c search_path={schema}"}
        )
        try:
            yield {
                "database_path": sqlite_path,
                "database_url": url.render_as_string(hide_password=False),
            }
        finally:
            with admin.engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        admin.engine.dispose()


@pytest.fixture
def ledger(database_options):
    db = Database(
        database_options["database_path"], database_options.get("database_url", "")
    )
    db.migrate()
    now = int(datetime(2026, 11, 29, 10, tzinfo=timezone.utc).timestamp())
    service = Ledger(db, clock=lambda: now)
    yield service
    db.engine.dispose()


@pytest.fixture
def client(database_options):
    app = create_app(Settings(**database_options), UnavailableModels())
    with TestClient(
        app, base_url="http://localhost", client=("127.0.0.1", 50000)
    ) as browser:
        yield browser
