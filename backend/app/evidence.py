"""Independent assertions for facts that must never be inferred from a cost."""

import re
from .normalization import normalized


MATERIAL = r"(?:materials?|பொருள்|மெட்டீரியல்|सामान)"
PAID = r"(?:paid|spent|settled|செலுத்தி\S*|கொடுத்தேன்|கட்டினேன்|खर्च|दिया)"


def material_payment_asserted(text: str) -> bool:
    value = normalized(text)
    if not re.search(MATERIAL, value):
        return False
    if re.search(r"(?:unpaid|not paid|haven't paid|செலுத்தவில்லை)", value):
        return True
    if re.search(
        r"\b(?:i|we|naan)\s+(?:have\s+|already\s+|have already\s+|just\s+)?" + PAID,
        value,
    ) or re.search(r"(?:நான்|நாங்கள்).{0,30}(?:செலுத்தினேன்|கொடுத்தேன்|கட்டினேன்)", value):
        if any(
            re.search(MATERIAL, clause) and re.search(PAID, clause)
            for clause in re.split(r"[.!?;]", value)
        ):
            return True
    if re.search(r"\bcustomer\b|kudutharu|கொடுத்தார்", value):
        return False
    return bool(
        re.search(MATERIAL + r"[^.!?;]{0,35}" + PAID, value)
        or re.search(
            PAID + r"[^.!?;]{0,20}(?:for|on|க்கு)[^.!?;]{0,15}" + MATERIAL, value
        )
    )


def material_payment_denied(text: str) -> bool:
    value = normalized(text)
    if re.search(r"\bcustomer\b|வாடிக்கையாளர்", value) and not re.search(
        r"\b(?:i|we|naan)\b|நான்", value
    ):
        return False
    return bool(
        re.search(MATERIAL, value)
        and re.search(
            r"\bunpaid\b|\bnot paid\b|haven't paid|have not paid|செலுத்தவில்லை", value
        )
    )


def unique_receipt_method(text: str) -> str | None:
    """Recover an explicit sole method beside a sole amount, not an inferred one."""
    value = normalized(text)
    if len(re.findall(r"\d[\d,]*(?:\.\d+)?", value)) != 1:
        return None
    found = []
    for pattern, method in [
        (r"\bcash\b|ரொக்கம்|கேஷ்", "cash"),
        (r"\b(?:upi|gpay|phonepe|paytm)\b|ஜிபே", "upi"),
        (r"\bbank\b|வங்கி", "bank"),
    ]:
        if re.search(pattern, value):
            found.append(method)
    return found[0] if len(found) == 1 and not material_payment_asserted(text) else None


def material_payment_only(text: str) -> bool:
    """A worker's outgoing expense cannot establish an incoming receipt."""
    return material_payment_asserted(text) and not re.search(
        r"\bcustomer\b|\breceived\b|\bgave\b|\bgot\b|kudutharu|pannitaru|"
        r"வந்தது|கொடுத்தார்|வாடிக்கையாளர்|ग्राहक|मिला",
        normalized(text),
    )


def explicit_clear(field: str, text: str) -> bool:
    value = normalized(text)
    aliases = {
        "customer": r"customer|name|பெயர்",
        "service": r"service|work|வேலை",
        "billed": r"bill|charge|total|கட்டணம்",
        "material": MATERIAL,
        "material_paid": MATERIAL,
        "received": r"received|receipt|payment|வந்த பணம்",
        "method": r"method|cash|upi|bank|முறை",
        "collection_date": r"date|collection|reminder|தேதி",
    }
    return bool(
        re.search(
            r"\b(?:clear|remove|delete|forget)\b|don't know|do not know|தெரியவில்லை|நீக்கு",
            value,
        )
        and re.search(aliases.get(field, r"(?!)"), value)
    )
