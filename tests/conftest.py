from datetime import datetime, timezone
import pytest
from backend.app.database import Database
from backend.app.domain import Ledger


@pytest.fixture
def ledger(tmp_path):
    db = Database(str(tmp_path / "ledger.sqlite3"))
    db.migrate()
    now = int(datetime(2026, 11, 29, 10, tzinfo=timezone.utc).timestamp())
    service = Ledger(db, clock=lambda: now)
    yield service
    db.engine.dispose()
