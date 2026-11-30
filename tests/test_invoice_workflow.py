"""Job-to-receipt regressions with a temporary ledger and unavailable providers."""
from uuid import uuid4
import pytest
from sqlalchemy import event
from backend.app.domain import DomainError, totals
from backend.app.schemas import ManualRequest
from test_api import client


def test_manual_job_correction_reload_and_selected_invoice(client):
    boot = client.get("/api/bootstrap").json()
    headers = {"Origin": "http://localhost", "X-CSRF-Token": boot["csrf_token"]}
    name = "கற்பனை வாடிக்கையாளர் Fictional Workshop"
    def manual(fields, draft=None, **extra):
        response = client.post("/api/drafts/manual", headers=headers, json={
            "fields": fields, "language": "en-IN", "draft_id": draft["id"] if draft else None,
            "expected_version": draft["version"] if draft else 0, **extra})
        assert response.status_code == 200, response.text
        return response.json()

    def confirm(draft, key):
        return client.post(f"/api/drafts/{draft['id']}/confirm", headers=headers, json={
            "expected_version": draft["version"], "summary_token": draft["summary_token"],
            "idempotency_key": key})

    original = manual({"customer": name, "service": "Pump repair", "billed": "1200",
                       "received": "400.25", "method": "cash"})["draft"]
    corrected = manual({"billed": "1300.25"}, original)["draft"]
    assert corrected["totals"]["outstanding_paise"] == 90000
    assert confirm(original, str(uuid4())).status_code == 409
    first = confirm(corrected, str(uuid4())).json()["operation"]["invoice_id"]
    other = manual({"customer": name, "service": "Fan replacement", "billed": "700",
                    "received": "0"})["draft"]
    second = confirm(other, str(uuid4())).json()["operation"]["invoice_id"]
    reloaded = client.get("/api/bootstrap").json()
    assert len(reloaded["dues"]) == 2
    second_before = client.get(f"/api/invoices/{second}").json()
    selected = manual({}, invoice_id=first)
    assert "Pump repair" in selected["response_text"] and first[:8] in selected["response_text"]
    summary = manual({"received": "900", "method": "upi"}, selected["draft"])
    assert "Pump repair" in summary["response_text"] and first[:8] in summary["response_text"]
    draft, key = summary["draft"], str(uuid4())
    operation = confirm(draft, key).json()["operation"]
    assert client.get(f"/api/operations/{key}").json() == operation
    assert confirm(draft, key).json()["operation"] == operation
    assert confirm(draft, str(uuid4())).status_code == 409
    detail = client.get(f"/api/invoices/{first}").json()
    assert detail["outstanding_paise"] == 0
    assert sorted(p["amount_paise"] for p in detail["payments"]) == [40025, 90000]
    assert client.get(f"/api/invoices/{second}").json() == second_before


def test_replacement_draft_rejects_delayed_turn_edit_and_cancel(client):
    headers = {"Origin": "http://localhost", "X-CSRF-Token": client.get("/api/bootstrap").json()["csrf_token"]}
    def post(path, body):
        return client.post(path, headers=headers, json=body)
    create = {"expected_version": 0, "fields": {"customer": "Fictional worker"}}
    first = post("/api/drafts/manual", create).json()["draft"]
    old = {"draft_id": first["id"], "expected_version": first["version"]}
    assert post("/api/drafts/cancel", old).status_code == 200
    replacement = post("/api/drafts/manual", create).json()["draft"]
    assert replacement["version"] == old["expected_version"]
    assert post("/api/drafts/cancel", old).status_code == 409
    assert post("/api/drafts/manual", {**old, "fields": {"billed": "2"}}).status_code == 409
    assert post("/api/turns", {**old, "text": "repeat", "turn_id": "delayed-turn"}).status_code == 409
    assert client.get("/api/state").json()["draft"] == replacement


def test_unknown_payment_balance_and_scoped_invoice_lookup(ledger):
    assert totals({"kind": "payment", "received_paise": 70000})["outstanding_paise"] is None
    from test_ledger import draft_job, manual_confirm
    invoice = manual_confirm(ledger, draft_job(ledger)["draft"])["invoice_id"]
    with pytest.raises(DomainError, match="Invoice not found"):
        ledger.detail("other", invoice)
    with pytest.raises(DomainError, match="Open invoice not found"):
        ledger.manual("other", "s", ManualRequest(expected_version=0, fields={}, invoice_id=invoice))
    assert ledger.state("other", "s")["draft"] is None


def test_turn_context_is_bounded_and_excludes_full_history(ledger):
    from test_ledger import draft_job, manual_confirm
    for i in range(7):
        manual_confirm(ledger, draft_job(ledger, name=f"Workshop {i}")["draft"])
    statements = []
    def capture(conn, cursor, statement, parameters, ctx, many):
        statements.append(statement.lower())
    event.listen(ledger.db.engine, "before_cursor_execute", capture)
    try:
        context = ledger.context("owner", "s")
    finally:
        event.remove(ledger.db.engine, "before_cursor_execute", capture)
    assert len(context["outstanding_invoices"]) == 5
    assert len(statements) == 2
    assert all("expenses" not in sql and "reminders" not in sql for sql in statements)


def test_balance_change_requires_new_summary_even_if_receipt_still_fits(ledger):
    from test_ledger import draft_job, manual_confirm
    invoice = manual_confirm(ledger, draft_job(ledger)["draft"])["invoice_id"]

    def receipt(sid):
        return ledger.manual("owner", sid, ManualRequest(
            invoice_id=invoice, expected_version=0, fields={"received": "100", "method": "upi"}
        ))["draft"]

    first, second = receipt("collector-a"), receipt("collector-b")
    manual_confirm(ledger, first, sid="collector-a")
    with pytest.raises(DomainError) as stale:
        manual_confirm(ledger, second, sid="collector-b")
    assert stale.value.code == "balance_conflict"
    reviewed = ledger.manual("owner", "collector-b", ManualRequest(
        draft_id=second["id"], expected_version=second["version"], fields={}
    ))["draft"]
    assert reviewed["totals"]["outstanding_paise"] == 30000
    now = ledger.clock()
    ledger.clock = lambda: now + 301
    with pytest.raises(DomainError) as expired:
        manual_confirm(ledger, reviewed, sid="collector-b")
    assert expired.value.code == "stale_confirmation"
    fresh = ledger.manual("owner", "collector-b", ManualRequest(
        draft_id=reviewed["id"], expected_version=reviewed["version"], fields={}
    ))["draft"]
    assert manual_confirm(ledger, fresh, sid="collector-b")["outstanding_paise"] == 30000

