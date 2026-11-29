"""Validate local JSON and retain only literal facts in the current utterance."""

import json
from ..normalization import copied
from ..schemas import Proposal


def parse_local_proposal(content: str, text: str) -> Proposal:
    content = content.strip()
    if content.startswith("```json") and content.endswith("```"):
        content = content[7:-3].strip()
    parsed = json.loads(content)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("changes"), list):
        raise ValueError("Expected an interpretation object")
    for change in parsed["changes"]:
        if not isinstance(change, dict):
            raise ValueError("Expected a structured change")
        value = change.get("value")
        change["evidence"] = value if isinstance(value, str) and value else text[:300]
    proposal = Proposal.model_validate(parsed)
    supported = [
        change
        for change in proposal.changes
        if change.value is None or copied(change.value, change.evidence, text)
    ]
    intent = proposal.intent
    if (
        intent in ("new_job", "update_draft", "record_payment", "select")
        and not supported
    ):
        intent = "unknown"
    return proposal.model_copy(update={"changes": supported, "intent": intent})
