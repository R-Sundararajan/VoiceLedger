from backend.app.short_answers import interpret_short_answer, complete_explicit_amounts
from backend.app.schemas import Proposal


def context(**data):
    return {"draft": {"state": "awaiting_confirmation", "data": data}}


def test_simple_missing_payment_answer_is_contextual():
    proposal = interpret_short_answer(
        "250", context(customer="Asha", service="repair", billed_paise=90000)
    )
    assert proposal.changes[0].field == "received"
    assert interpret_short_answer("250", {}) is None
    assert (
        interpret_short_answer(
            "250",
            context(
                customer="Asha",
                service="repair",
                billed_paise=90000,
                received_paise=10000,
            ),
        )
        is None
    )


def test_negation_and_financial_changes_do_not_bypass_interpretation():
    for text in (
        "don't save",
        "yes save but material 450",
        "seri save pannadhe",
        "not yet",
        "save 500",
    ):
        assert interpret_short_answer(text, context()) is None
    assert (
        interpret_short_answer("okay please confirm this", context()).intent
        == "confirm"
    )


def test_correction_negation_is_not_cancellation():
    proposal = interpret_short_answer("Actually, material cost is 638.75", context())
    assert proposal.intent == "update_draft"
    assert proposal.changes[0].field == "material"
    assert proposal.changes[0].value == "638.75"
    assert interpret_short_answer("cancel", context()).intent == "cancel"


def test_single_expense_statement_and_ambiguous_contrast():
    proposal = interpret_short_answer("We paid 725 for materials.", context())
    assert proposal.changes[0].field == "material_paid"
    assert proposal.changes[0].value == "725"
    for text in (
        "Material cost is not 450",
        "material cost 400 no 450",
        "I paid 450 and customer paid 1000",
        "Don't save, material cost 450",
    ):
        assert interpret_short_answer(text, context()) is None


def test_known_customer_receipt_and_questions_are_distinct():
    outstanding = {
        "outstanding_invoices": [{"customer": "Asha", "outstanding_paise": 87000}]
    }
    proposal = interpret_short_answer("Asha paid 275.50 through PhonePe.", outstanding)
    assert proposal.intent == "record_payment"
    assert [(c.field, c.value) for c in proposal.changes] == [
        ("customer", "Asha"),
        ("received", "275.50"),
        ("method", "PhonePe"),
    ]
    for text in (
        "Has Asha paid 275.50 through PhonePe?",
        "Asha has not paid 275.50 cash",
        "Asha will have paid 275 cash",
        "Asha paid 200 cash and 75 UPI",
        "Asha material cost 275 cash paid",
    ):
        assert interpret_short_answer(text, outstanding) is None


def test_explicit_labelled_amount_cannot_be_lost_or_override_a_correction():
    empty = Proposal(intent="new_job", changes=[])
    result = complete_explicit_amounts(
        empty, "லலிதா வீட்டில் வேலை. கட்டணம் 970 ரூபாய். பொருள் செலவு 165 ரூபாய்."
    )
    assert [(c.field, c.value) for c in result.changes] == [
        ("billed", "970"),
        ("material", "165"),
    ]
    assert complete_explicit_amounts(empty, "Bill 2.350 rupees").changes == []
    assert (
        complete_explicit_amounts(empty, "Material cost 400, sorry 450").changes == []
    )
    query = Proposal(intent="query_dues", changes=[])
    assert complete_explicit_amounts(query, "bill 970").changes == []
