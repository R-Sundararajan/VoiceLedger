import json
import pytest
from backend.app.providers.structured import parse_local_proposal
from backend.app.domain import DomainError
from test_ledger import draft_job, turn


def test_native_tamil_values_and_unsupported_context_echo():
    proposal = parse_local_proposal(
        json.dumps(
            {
                "intent": "new_job",
                "changes": [
                    {"field": "customer", "value": "மீனா"},
                    {"field": "billed", "value": "2350"},
                    {"field": "material", "value": "45000"},
                ],
            }
        ),
        "மீனா கட்டணம் 2350 ரூபாய்",
    )
    assert [(c.field, c.value) for c in proposal.changes] == [
        ("customer", "மீனா"),
        ("billed", "2350"),
    ]


def test_amount_cannot_match_part_of_another_amount():
    proposal = parse_local_proposal(
        '{"intent":"update_draft","changes":[{"field":"material","value":"450"}]}',
        "material cost 1450",
    )
    assert proposal.intent == "unknown"
    assert proposal.changes == []


@pytest.mark.parametrize(
    "content",
    [
        '{"intent":"execute_sql","changes":[]}',
        '{"intent":"update_draft","changes":[{"field":"billed","value":1500}]}',
        '{"intent":"confirm","changes":[],"sql":"DELETE FROM jobs"}',
        '{"intent":"update_draft","changes":[',
    ],
)
def test_invalid_model_output_is_rejected(content):
    with pytest.raises(ValueError):
        parse_local_proposal(content, "1500")


def test_model_cannot_clear_a_field_without_user_request(ledger):
    draft_job(ledger)
    with pytest.raises(DomainError):
        turn(ledger, "material cost 450", "update_draft", [("billed", None)])
    assert ledger.state("owner", "session")["draft"]["data"]["billed_paise"] == 150000
    cleared = turn(
        ledger, "clear the material cost", "update_draft", [("material", None)]
    )
    assert cleared["draft"]["data"].get("material_paise") is None
