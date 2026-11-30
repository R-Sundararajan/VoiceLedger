"""Conservative fast paths; open-ended speech always uses the interpreter."""

import re
from .normalization import money, InvalidFact, normalized, positive_confirmation, command_text, payment_method
from .schemas import Proposal, Change
from .voice_languages import GUIDES
from .evidence import material_payment_asserted, unique_receipt_method


def complete_explicit_amounts(proposal: Proposal, text: str) -> Proposal:
    """Recover omitted literal, labelled amounts; never resolve a contrast/guess."""
    if proposal.intent not in ("new_job", "update_draft") or re.search(
        r"\?|\b(?:not|no|sorry|instead|rather|actually|if|maybe|about|approximately|illa)\b|இல்லை",
        normalized(text),
    ):
        return proposal
    changes = list(proposal.changes)
    present = {change.field for change in changes}
    for field, label in [
        ("billed", r"\bbill(?:ed)?\b|\btotal charge\b|கட்டணம்"),
        ("material", r"\bmaterials? (?:cost|expense)\b|பொருள் செலவு|மெட்டீரியல் செலவு"),
        ("received", r"\breceived\b|\bcustomer paid\b|வந்த பணம்|பணம் வந்தது"),
    ]:
        if field in present or len(changes) >= 12:
            continue
        matches = list(
            re.finditer(
                r"(?:"
                + label
                + r")\s*(?:(?:is|was)\s+|[:=]\s*)?(?P<value>₹?\d[\d,]*(?:\.\d+)?)(?![\d.])",
                text,
                re.IGNORECASE,
            )
        )
        if len(matches) != 1:
            continue
        match = matches[0]
        try:
            money(match.group("value"))
        except InvalidFact:
            continue
        changes.append(
            Change(field=field, value=match.group("value"), evidence=match.group())
        )
    return proposal.model_copy(update={"changes": changes})


def known_customer_receipt(text: str, context: dict) -> Proposal | None:
    """Recognize an explicit, single incoming receipt for a named open invoice."""
    clean = normalized(text)
    if (
        material_payment_asserted(text)
        or re.search(
            r"\?|\b(?:who|what|when|how|did|has|have|will|would|could|should|if|maybe|might|not)\b|n't|யார்|எவ்வளவு|எப்ப|கொடுத்தாரா|இல்லை",
            clean,
        )
        or not re.search(
            r"\b(?:paid|received|gave|kudutharu|pannitaru|pannittaru)\b|கொடுத்தார்|செலுத்தினார்|வந்தது",
            clean,
        )
        or not unique_receipt_method(text)
    ):
        return None
    amounts = re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d{1,2})?(?![\w.])", text)
    if len(amounts) != 1:
        return None
    names = {row["customer"] for row in context.get("outstanding_invoices", [])}
    mentions = [
        match.group()
        for name in names
        if (
            match := re.search(
                r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.IGNORECASE
            )
        )
    ]
    method = re.search(
        r"\b(?:cash|upi|gpay|phonepe|paytm|bank)\b|ரொக்கம்|கேஷ்|ஜிபே|வங்கி",
        text,
        re.IGNORECASE,
    )
    if len(mentions) != 1 or not method:
        return None
    try:
        money(amounts[0])
    except InvalidFact:
        return None
    return Proposal(
        intent="record_payment",
        changes=[
            {"field": field, "value": value, "evidence": value}
            for field, value in [
                ("customer", mentions[0]),
                ("received", amounts[0]),
                ("method", method.group()),
            ]
        ],
    )


def explicit_english_repair(text: str) -> Proposal | None:
    """A complete repair statement with a named customer, one bill and one receipt."""
    name = r"[A-Za-z]+(?:[ -][A-Za-z]+){0,2}"
    item = r"(?:fan|pump|tap|motor|switch|light|socket|heater|fridge)"
    rupees = r"(?:₹\s*)?(\d+(?:,\d{3})*(?:\.\d{1,2})?)(?: rupees?)?"
    match = re.fullmatch(
        rf"i repaired (?P<service>(?:(?:a|the) {item} for (?P<after>{name})|"
        rf"(?P<before>{name})['’]s {item}))[.,]\s+the bill was {rupees}[.,]\s+"
        rf"(?:she|he|they|the customer) paid {rupees} (?:in|by|via) (cash|upi|bank transfer)[.!]?",
        text.strip(), re.I,
    )
    if not match:
        return None
    customer = match["after"] or match["before"]
    billed, received, method = match.groups()[-3:]
    if customer.casefold() in {"nobody", "no one", "someone", "somebody", "a customer"}:
        return None
    for amount in (billed, received):
        try:
            money(amount)
        except InvalidFact:
            return None
    facts = [("customer", customer), ("service", text.strip()[2:match.end("service")]),
             ("billed", billed), ("received", received), ("method", method)]
    return Proposal(intent="new_job", changes=[
        Change(field=field, value=value, evidence=value) for field, value in facts
    ])


def interpret_short_answer(text: str, context: dict, language="en-IN") -> Proposal | None:
    clean = command_text(text)
    guide = GUIDES[language]
    if clean == normalized(guide.cancel):
        return Proposal(intent="cancel", changes=[])
    if clean.rstrip("?؟") == normalized(guide.dues):
        return Proposal(intent="query_dues", changes=[])
    if clean in ("cancel", "cancel it", "ரத்து செய்", "ரத்து", "रद्द करो"):
        return Proposal(intent="cancel", changes=[])
    draft = context.get("draft")
    if not draft:
        if language == "en-IN":
            repair = explicit_english_repair(text)
            if repair:
                return repair
        return known_customer_receipt(text, context)
    if clean in (normalized(guide.repeat), "repeat", "repeat that", "மீண்டும் சொல்லு"):
        return Proposal(intent="repeat", changes=[])
    if draft["state"] == "awaiting_confirmation" and positive_confirmation(text, language):
        return Proposal(intent="confirm", changes=[])
    data = draft["data"]
    # Match a complete labelled correction or receipt. Each value is copied from the turn.
    for field, template in (("billed", guide.correction), ("received", guide.payment)):
        if field == "billed" and data.get("kind") == "payment":
            continue
        before, after = normalized(template).split("{amount}")
        match = re.fullmatch(re.escape(before) + r"([\w\u0300-\u036f\u0900-\u0d7f\u0600-\u06ff., ]+)" + re.escape(after), clean)
        if match:
            amount = match.group(1)
            # Mixed text and digits must be a fully understood number, never a qualifier.
            if any(c.isdigit() for c in amount) and not re.fullmatch(r"\d+(?:,\d+)*(?:\.\d{1,2})?", amount):
                continue
            try:
                money(amount)
            except InvalidFact:
                continue
            changes = [Change(field=field, value=amount, evidence=amount)]
            if field == "received":
                for word in clean.split():
                    try:
                        if payment_method(word) == "cash":
                            changes.append(Change(field="method", value=word, evidence=word))
                            break
                    except InvalidFact:
                        continue
            return Proposal(intent="update_draft", changes=changes)
    # These are complete, single-fact statements with an explicit field and
    # literal amount. Complex narratives, contrasts and number words use the LLM.
    amount = r"(?P<amount>[₹]?\d[\d,]*(?:\.\d{1,2})?)(?:\s*(?:rupees?|rs|ரூபாய்))?"
    correction = r"(?:(?:no|actually|sorry|correction|illa|இல்லை)[,\s]+)?"
    patterns = [
        (
            "material",
            correction
            + r"(?:the )?(?:materials? (?:cost|expense)|பொருள் செலவு|மெட்டீரியல் செலவு)\s*(?:(?:is|was|should be|actually)\s+|[=:]\s*)?"
            + amount,
        ),
        (
            "material_paid",
            r"(?:i|we|naan)\s+(?:(?:have|already)\s+)?paid\s+"
            + amount
            + r"\s+(?:for|towards)\s+(?:the\s+)?materials?",
        ),
    ]
    if data.get("kind", "job") == "job":
        for field, pattern in patterns:
            match = re.fullmatch(pattern + r"[.!]?", clean)
            if match:
                value = match.group("amount")
                try:
                    money(value)
                except InvalidFact:
                    continue
                return Proposal(
                    intent="update_draft",
                    changes=[{"field": field, "value": value, "evidence": value}],
                )
    if data.get("choices") and (
        clean.isdecimal()
        or clean
        in (
            "1",
            "2",
            "one",
            "two",
            "first",
            "second",
            "முதல்",
            "இரண்டாவது",
            "third",
            "மூன்றாவது",
        )
    ):
        return Proposal(
            intent="select",
            changes=[{"field": "choice", "value": text, "evidence": text}],
        )
    field = None
    if (
        data.get("kind") != "payment"
        and data.get("customer")
        and data.get("service")
        and data.get("billed_paise") is None
    ):
        field = "billed"
    elif (data.get("billed_paise") is not None or data.get("invoice_id")) and data.get("received_paise") is None:
        field = "received"
    if field and re.fullmatch(r"[₹\d., ]+(?:rupees?|rs|inr)?", clean):
        try:
            money(clean)
            return Proposal(
                intent="update_draft",
                changes=[{"field": field, "value": text, "evidence": text}],
            )
        except InvalidFact:
            pass
    if (
        data.get("received_paise", 0)
        and not data.get("method")
        and clean in ("cash", "upi", "gpay", "bank", "ரொக்கம்", "கேஷ்")
    ):
        return Proposal(
            intent="update_draft",
            changes=[{"field": "method", "value": text, "evidence": text}],
        )
    return None
