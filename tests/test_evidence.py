from backend.app.evidence import material_payment_asserted, unique_receipt_method
from test_ledger import draft_job, turn
import pytest
from backend.app.domain import DomainError


def test_incurred_cost_cannot_establish_expense_payment(ledger):
    draft_job(ledger)
    result = turn(
        ledger,
        "Illa, material cost 450.",
        "update_draft",
        [("material", "450"), ("material_paid", "450")],
    )
    assert result["draft"]["data"].get("material_paid_paise") is None
    assert result["draft"]["totals"]["net_cash_paise"] is None


def test_explicit_expense_payment_and_receipt_method_are_distinct():
    assert material_payment_asserted("I paid 450 for the materials.")
    assert material_payment_asserted("Materials already paid 450")
    assert not material_payment_asserted("Material cost 450")
    assert not material_payment_asserted("Customer paid 1000 including materials 450")
    assert not material_payment_asserted(
        "I finished work. Customer paid 1000. Material cost 450."
    )
    assert not material_payment_asserted("I paid 500 for rent. Material cost 450.")
    assert (
        unique_receipt_method("1000 cash kudutharu. Balance Friday tharuvaru.")
        == "cash"
    )
    assert unique_receipt_method("1000 cash and material 450 UPI") is None


def test_worker_expense_payment_cannot_change_customer_receipt(ledger):
    draft_job(ledger)
    result = turn(
        ledger,
        "I paid 400 for materials in cash.",
        "update_draft",
        [("material_paid", "400"), ("received", "400"), ("method", "cash")],
    )
    assert result["draft"]["data"]["received_paise"] == 100000
    assert result["draft"]["data"]["material_paid_paise"] == 40000


def test_mixed_expense_and_customer_payment_are_independent(ledger):
    draft_job(ledger)
    result = turn(
        ledger,
        "I paid 400 for materials and received 1200 cash from the customer.",
        "update_draft",
        [("material_paid", "400"), ("received", "1200"), ("method", "cash")],
    )
    assert result["draft"]["data"]["received_paise"] == 120000
    assert result["draft"]["data"]["material_paid_paise"] == 40000


def test_unpaid_materials_cannot_become_paid_expenses(ledger):
    draft_job(ledger)
    with pytest.raises(DomainError):
        turn(
            ledger,
            "Materials 400 are not paid yet",
            "update_draft",
            [("material_paid", "400")],
        )
    result = turn(
        ledger,
        "Materials are not paid",
        "update_draft",
        [("material_paid", "not paid")],
    )
    assert result["draft"]["data"]["material_paid_paise"] == 0
    assert result["draft"]["totals"]["net_cash_paise"] == 100000
