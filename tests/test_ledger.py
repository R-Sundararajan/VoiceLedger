from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import date
from uuid import uuid4
import pytest
from sqlalchemy import select, func
from backend.app.domain import DomainError, totals
from backend.app.models import Customer, Job, Invoice, Payment, Reminder, Audit
from backend.app.normalization import (
    InvalidFact,
    collection_date,
    money,
)
from backend.app.schemas import Proposal, TurnRequest, ConfirmRequest


def turn(
    ledger,
    text,
    intent,
    changes=(),
    sid="session",
    business="owner",
    version=None,
    token=None,
    turn_id=None,
):
    active = ledger.state(business, sid)["draft"]
    request = TurnRequest(
        text=text,
        draft_id=active["id"] if active and version != 0 else None,
        turn_id=turn_id or str(uuid4()),
        expected_version=version
        if version is not None
        else active["version"]
        if active
        else 0,
        summary_token=token
        if token is not None
        else active["summary_token"]
        if active
        else None,
        language="en-IN",
    )
    proposal = Proposal(
        intent=intent,
        changes=[
            {
                "field": field,
                "value": value,
                "evidence": value if value is not None else text,
            }
            for field, value in changes
        ],
    )
    return ledger.apply(business, sid, request, proposal)


def draft_job(ledger, sid="session", name="Ramesh"):
    result = turn(
        ledger,
        f"{name} wiring work 1500 material 400",
        "new_job",
        [
            ("customer", name),
            ("service", "wiring work"),
            ("billed", "1500"),
            ("material", "400"),
        ],
        sid=sid,
    )
    assert result["draft"]["state"] == "clarifying"
    return turn(
        ledger,
        "1000 cash Friday",
        "update_draft",
        [("received", "1000"), ("method", "cash"), ("collection_date", "Friday")],
        sid=sid,
    )


def manual_confirm(ledger, draft, sid="session", key=None, business="owner"):
    return ledger.confirm(
        business,
        sid,
        draft["id"],
        ConfirmRequest(
            expected_version=draft["version"],
            summary_token=draft["summary_token"],
            idempotency_key=key or str(uuid4()),
        ),
    )


def count(ledger, model):
    with ledger.db.session() as session:
        return session.scalar(select(func.count()).select_from(model))


def test_full_correction_job_and_later_settlement(ledger):
    first = draft_job(ledger)
    assert count(ledger, Customer) == count(ledger, Job) == count(ledger, Invoice) == 0
    old_token = first["draft"]["summary_token"]
    result = turn(ledger, "No, material 450", "update_draft", [("material", "450")])
    data = result["draft"]["data"]
    assert (
        data["customer"],
        data["service"],
        data["billed_paise"],
        data["received_paise"],
    ) == ("Ramesh", "Electrical wiring", 150000, 100000)
    assert result["draft"]["summary_token"] != old_token
    assert result["draft"]["totals"] == {
        "outstanding_paise": 50000,
        "margin_paise": 105000,
        "net_cash_paise": None,
    }
    result = turn(
        ledger, "Materials paid 450", "update_draft", [("material_paid", "450")]
    )
    assert result["draft"]["totals"]["net_cash_paise"] == 55000
    saved = turn(ledger, "Yes save it", "confirm")
    assert saved["operation"]["outstanding_paise"] == 50000
    assert count(ledger, Invoice) == count(ledger, Job) == count(ledger, Payment) == 1
    assert (
        ledger.state("owner", "session")["dues"][0]["collection_date"] == "2026-12-04"
    )
    later = turn(
        ledger,
        "Ramesh 500 GPay",
        "record_payment",
        [("customer", "Ramesh"), ("received", "500"), ("method", "GPay")],
    )
    manual_confirm(ledger, later["draft"])
    assert not ledger.state("owner", "session")["dues"]
    assert count(ledger, Invoice) == count(ledger, Job) == 1
    assert count(ledger, Payment) == 2
    with ledger.db.session() as session:
        assert session.scalar(select(Reminder)).state == "resolved"
        assert session.scalar(select(func.sum(Payment.amount_paise))) == 150000


@pytest.mark.parametrize(
    "text",
    [
        "No, don't save",
        "not yet",
        "seri save pannadhe",
        "வேண்டாம் சேமிக்காதே",
        "नहीं सेव मत करो",
        "cancel",
        "never save",
    ],
)
def test_negated_confirmation_never_commits(ledger, text):
    draft_job(ledger)
    turn(ledger, text, "confirm")
    assert count(ledger, Invoice) == 0


def test_current_summary_required_and_expired_summary_rejected(ledger):
    old = draft_job(ledger)["draft"]
    turn(ledger, "material 450", "update_draft", [("material", "450")])
    with pytest.raises(DomainError):
        manual_confirm(ledger, old)
    current = ledger.state("owner", "session")["draft"]
    ledger.clock = lambda: 9999999999
    with pytest.raises(DomainError):
        manual_confirm(ledger, current)
    assert count(ledger, Job) == 0


def test_same_key_replay_changed_payload_and_second_key(ledger):
    draft = draft_job(ledger)["draft"]
    first = manual_confirm(ledger, draft, key="repeat-key")
    assert manual_confirm(ledger, draft, key="repeat-key") == first
    with pytest.raises(DomainError):
        manual_confirm(
            ledger,
            {**draft, "summary_token": "another-summary-token"},
            key="repeat-key",
        )
    with pytest.raises(DomainError):
        manual_confirm(ledger, draft, key="different-key")
    assert count(ledger, Job) == 1


def test_concurrent_confirmation_creates_one_transaction(ledger):
    draft = draft_job(ledger)["draft"]

    def confirm(index):
        try:
            return manual_confirm(ledger, draft, key=f"parallel-key-{index}")
        except DomainError:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(confirm, (1, 2)))
    assert sum(result is not None for result in results) == 1
    assert count(ledger, Job) == count(ledger, Invoice) == count(ledger, Audit) == 1


def test_two_payment_drafts_cannot_overpay_same_invoice(ledger):
    manual_confirm(ledger, draft_job(ledger)["draft"])

    def prepare(sid):
        return turn(
            ledger,
            "Ramesh 500 cash",
            "record_payment",
            [("customer", "Ramesh"), ("received", "500"), ("method", "cash")],
            sid=sid,
        )["draft"]

    a, b = prepare("payer-a"), prepare("payer-b")
    start = Barrier(2)

    def confirm(target):
        sid, draft = target
        start.wait(timeout=5)
        try:
            return manual_confirm(ledger, draft, sid=sid)["outstanding_paise"]
        except DomainError as exc:
            assert exc.code == "balance_conflict"
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(confirm, [("payer-a", a), ("payer-b", b)]))
    assert outcomes.count(0) == outcomes.count(None) == 1
    assert count(ledger, Payment) == 2


def test_unknown_is_not_zero_or_paid_expense(ledger):
    assert totals({"billed_paise": 150000})["outstanding_paise"] is None
    assert (
        totals({"billed_paise": 150000, "received_paise": 0})["outstanding_paise"]
        == 150000
    )
    assert (
        totals(
            {"billed_paise": 150000, "received_paise": 100000, "material_paise": 45000}
        )["net_cash_paise"]
        is None
    )
    assert (
        totals({"received_paise": 100000, "material_paid_paise": 0})["net_cash_paise"]
        == 100000
    )


def test_dues_and_confirmation_are_business_scoped(ledger):
    draft = draft_job(ledger)["draft"]
    with pytest.raises(DomainError):
        manual_confirm(ledger, draft, business="other")
    manual_confirm(ledger, draft)
    assert ledger.state("other", "session")["records"] == []


def test_turn_replay_and_stale_turn(ledger):
    text = "Meena plumbing 900"
    result = turn(
        ledger,
        text,
        "new_job",
        [("customer", "Meena"), ("service", "plumbing"), ("billed", "900")],
        turn_id="unique-turn-1",
    )
    assert (
        turn(
            ledger,
            text,
            "new_job",
            [("customer", "Meena"), ("service", "plumbing"), ("billed", "900")],
            turn_id="unique-turn-1",
            version=0,
        )
        == result
    )
    with pytest.raises(DomainError):
        turn(ledger, "different", "unknown", turn_id="unique-turn-1", version=0)
    with pytest.raises(DomainError):
        turn(ledger, "cash", "update_draft", [("method", "cash")], version=0)


def test_cancellation_never_creates_customer(ledger):
    draft_job(ledger)
    turn(ledger, "cancel", "cancel")
    assert ledger.state("owner", "session")["draft"] is None
    assert count(ledger, Customer) == 0


def test_initial_receipt_reply_stays_in_active_job(ledger):
    first = turn(
        ledger,
        "Asha repair 800",
        "new_job",
        [("customer", "Asha"), ("service", "repair"), ("billed", "800")],
    )
    second = turn(
        ledger, "500 cash", "record_payment", [("received", "500"), ("method", "cash")]
    )
    assert first["draft"]["id"] == second["draft"]["id"]
    assert second["draft"]["data"]["kind"] == "job"
    assert second["draft"]["data"]["received_paise"] == 50000
    assert count(ledger, Invoice) == 0


def test_unsupported_model_evidence_cannot_change_amount(ledger):
    draft_job(ledger)
    with pytest.raises(DomainError):
        turn(ledger, "material 1450", "update_draft", [("material", "450")])
    assert ledger.state("owner", "session")["draft"]["data"]["material_paise"] == 40000


def test_duplicate_customer_name_requires_selection(ledger):
    with ledger.db.session(write=True) as session:
        session.add_all(
            [
                Customer(
                    id=str(uuid4()),
                    business_id="owner",
                    name="Asha",
                    normalized_name="asha",
                )
                for _ in range(3)
            ]
        )
    result = draft_job(ledger, name="Asha")
    assert result["draft"]["state"] == "clarifying"
    assert len(result["draft"]["data"]["choices"]) == 3
    selected = result["draft"]["data"]["choices"][2]["id"]
    result = turn(ledger, "3", "select", [("choice", "3")])
    assert result["draft"]["data"]["customer_id"] == selected
    assert result["draft"]["state"] == "awaiting_confirmation"
    assert count(ledger, Invoice) == 0


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1,500 rupees", 150000),
        ("15.25", 1525),
        ("one thousand five hundred", 150000),
        ("ஆயிரத்து ஐந்நூறு", 150000),
        ("aayirathu ainnooru", 150000),
        ("पंद्रह सौ", 150000),
        ("nothing", 0),
        ("1000 cash kudutharu", 100000),
        ("50 paise", 50),
    ],
)
def test_exact_normalization(text, expected):
    assert money(text) == expected


@pytest.mark.parametrize("text", ["-20", "15.234", "a few hundred", "10000001"])
def test_ambiguous_or_invalid_amount_rejected(text):
    with pytest.raises(InvalidFact):
        money(text)


def test_relative_dates_are_explicit_and_local():
    assert collection_date("Friday", date(2026, 11, 29)) == "2026-12-04"
    with pytest.raises(InvalidFact):
        collection_date("Friday", date(2026, 12, 4))
    with pytest.raises(InvalidFact):
        collection_date("2026-11-28", date(2026, 11, 29))
