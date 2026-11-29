import pytest
from sqlalchemy import event, select, func
from backend.app.domain import Ledger
from backend.app.models import Job, Customer, Invoice, Payment
from test_ledger import draft_job, manual_confirm


def test_failed_audit_rolls_back_entire_financial_commit(ledger):
    draft = draft_job(ledger)["draft"]

    def interrupt(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO audit_events"):
            raise RuntimeError("Injected transaction failure in isolated test")

    event.listen(ledger.db.engine, "before_cursor_execute", interrupt)
    try:
        with pytest.raises(RuntimeError):
            manual_confirm(ledger, draft)
    finally:
        event.remove(ledger.db.engine, "before_cursor_execute", interrupt)
    with ledger.db.session() as session:
        for model in (Customer, Job, Invoice, Payment):
            assert session.scalar(select(func.count()).select_from(model)) == 0
    assert ledger.state("owner", "session")["draft"]["state"] == "awaiting_confirmation"
    manual_confirm(ledger, draft)


def test_engine_reopen_preserves_records_and_replay_identity(ledger):
    draft = draft_job(ledger)["draft"]
    result = manual_confirm(ledger, draft, key="persistent-key")
    ledger.db.engine.dispose()
    reopened = Ledger(ledger.db, ledger.clock)
    assert (
        reopened.state("owner", "session")["records"][0]["outstanding_paise"] == 50000
    )
    assert manual_confirm(reopened, draft, key="persistent-key") == result
