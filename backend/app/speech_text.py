"""Speech-only number expansion; stored/displayed financial values never change.

Tamil cardinal forms follow Unicode CLDR spellout rules. See THIRD_PARTY.md.
"""

from datetime import date
import re

ONES = "பூஜ்யம் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது பத்து பதினொன்று பன்னிரண்டு பதின்மூன்று பதினான்கு பதினைந்து பதினாறு பதினேழு பதினெட்டு பத்தொன்பது".split()
PREFIX = "ஒன்ற இரண்ட மூன்ற நான்க ஐந்த ஆற ஏழ எட்ட ஒன்பத பத்த பதினொன்ற பன்னிரண்ட பதின்மூன்ற பதினான்க பதினைந்த பதினாற பதினேழ பதினெட்ட பத்தொன்பத".split()
TENS = "இருபது முப்பது நாற்பது ஐம்பது அறுபது எழுபது எண்பது தொண்ணூறு".split()
TENS_JOIN = "இருபத்து முப்பத்து நாற்பத்து ஐம்பத்து அறுபத்து எழுபத்து எண்பத்து தொண்ணூற்று".split()
HUNDREDS = "நூறு இருநூறு முந்நூறு நானூறு ஐநூறு அறுநூறு எழுநூறு எண்நூறு தொள்ளாயிரம்".split()
HUNDREDS_JOIN = (
    "நூற்று இருநூற்று முந்நூற்று நானூற்று ஐநூற்று அறுநூற்று எழுநூற்று எண்நூற்று தொள்ளாயிரத்து".split()
)
MONTHS = "ஜனவரி பிப்ரவரி மார்ச் ஏப்ரல் மே ஜூன் ஜூலை ஆகஸ்ட் செப்டம்பர் அக்டோபர் நவம்பர் டிசம்பர்".split()


def tamil_number(value: int) -> str:
    if not 0 <= value <= 10000000:
        raise ValueError("Number outside supported speech range")
    if value < 20:
        return ONES[value]
    if value < 100:
        tens, rest = divmod(value, 10)
        return TENS[tens - 2] if not rest else TENS_JOIN[tens - 2] + " " + ONES[rest]
    if value < 1000:
        hundreds, rest = divmod(value, 100)
        return (
            HUNDREDS[hundreds - 1]
            if not rest
            else HUNDREDS_JOIN[hundreds - 1] + " " + tamil_number(rest)
        )
    if value < 100000:
        thousands, rest = divmod(value, 1000)
        if thousands == 1:
            prefix = "ஆயிர"
        else:
            if thousands < 20:
                prefix = PREFIX[thousands - 1]
            else:
                tens, units = divmod(thousands, 10)
                prefix = (
                    TENS[tens - 2][:-1]
                    if not units
                    else TENS_JOIN[tens - 2] + " " + PREFIX[units - 1]
                )
            prefix += "ாயிர"
        return prefix + ("ம்" if not rest else "த்து " + tamil_number(rest))
    if value < 10000000:
        lakhs, rest = divmod(value, 100000)
        prefix = "ஒரு" if lakhs == 1 else tamil_number(lakhs)
        return prefix + (" லட்சம்" if not rest else " லட்சத்து " + tamil_number(rest))
    return "ஒரு கோடி"


def speech_text(text: str, language: str) -> str:
    if language != "ta-IN":
        return text.replace("₹", "rupees " if language == "en-IN" else "रुपये ")

    def spoken_date(match):
        try:
            value = date.fromisoformat(match.group())
        except ValueError:
            return match.group()
        return f"{tamil_number(value.day)} {MONTHS[value.month - 1]} {tamil_number(value.year)}"

    text = re.sub(r"\b20\d{2}-\d{2}-\d{2}\b", spoken_date, text)

    def spoken_amount(match):
        whole = int(match.group(1).replace(",", ""))
        if whole > 10000000:
            return match.group()
        result = tamil_number(whole)
        fraction = match.group(2)
        if match.group().startswith("₹"):
            result += " ரூபாய்"
            if fraction and int(fraction):
                result += " " + tamil_number(int(fraction.ljust(2, "0"))) + " பைசா"
        elif fraction:
            result += " புள்ளி " + " ".join(ONES[int(digit)] for digit in fraction)
        return result

    return re.sub(r"₹?(\d[\d,]*)(?:\.(\d{1,2}))?(?!\d)", spoken_amount, text)
