from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import re
import unicodedata
from .speech_text import (
    ONES as TAMIL_ONES,
    TENS,
    TENS_JOIN,
    HUNDREDS,
    HUNDREDS_JOIN,
    tamil_number,
)


class InvalidFact(ValueError):
    pass


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


ONES = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        range(20),
    )
)
ONES.update(
    dict(
        zip(
            "twenty thirty forty fifty sixty seventy eighty ninety".split(),
            range(20, 100, 10),
        )
    )
)
ONES.update(
    {
        "a": 1,
        "an": 1,
        "oru": 1,
        "onnu": 1,
        "rendu": 2,
        "moonu": 3,
        "naalu": 4,
        "anju": 5,
        "aaru": 6,
        "ezhu": 7,
        "ettu": 8,
        "ombathu": 9,
        "pathu": 10,
        "nooru": 100,
        "naanooru": 400,
        "nannooru": 400,
        "ainooru": 500,
        "ainnooru": 500,
        "aimbathu": 50,
        "irunooru": 200,
        "munnooru": 300,
        "ஒன்று": 1,
        "ஒரு": 1,
        "இரண்டு": 2,
        "மூன்று": 3,
        "நான்கு": 4,
        "ஐந்து": 5,
        "பத்து": 10,
        "இருபது": 20,
        "நூறு": 100,
        "நானூறு": 400,
        "நானூற்று": 400,
        "ஐநூறு": 500,
        "ஐந்நூறு": 500,
        "ஐம்பது": 50,
        "एक": 1,
        "दो": 2,
        "तीन": 3,
        "पांच": 5,
        "दस": 10,
        "पंद्रह": 15,
        "पचास": 50,
    }
)
SCALES = {
    "hundred": 100,
    "thousand": 1000,
    "lakh": 100000,
    "lakhs": 100000,
    "crore": 10000000,
    "aayiram": 1000,
    "aayirathu": 1000,
    "ஆயிரம்": 1000,
    "ஆயிரத்து": 1000,
    "லட்சம்": 100000,
    "सौ": 100,
    "हजार": 1000,
    "हज़ार": 1000,
    "लाख": 100000,
}
ONES.update({word: value for value, word in enumerate(TAMIL_ONES)})
for words, first, step in (
    (TENS, 20, 10),
    (TENS_JOIN, 20, 10),
    (HUNDREDS, 100, 100),
    (HUNDREDS_JOIN, 100, 100),
):
    ONES.update({word: first + index * step for index, word in enumerate(words)})
TAMIL_THOUSANDS = {}
for thousands in range(1, 100):
    word = tamil_number(thousands * 1000)
    TAMIL_THOUSANDS[word] = thousands * 1000
    TAMIL_THOUSANDS[word[:-2] + "த்து"] = thousands * 1000
ZERO = {
    "nothing",
    "none",
    "unpaid",
    "not paid",
    "no payment",
    "nothing received",
    "kudukkala",
    "தரல",
    "இல்லை",
    "ஒன்றும் இல்லை",
}


# Common recognizer outputs such as "५ सौ", "পাঁচশো" and "5 వేల".
# Only scale a complete numeric phrase; leave unfamiliar words for clarification.
REGIONAL_SCALES = {
    **dict.fromkeys("सौ शंभर शे শত শো শ હંડ્રેડ સો వంద వందలు ನೂರು ನೂರ ಹಂಡ್ರೆಡ್ നൂറ് நூறு ਸੌ سو".split(), 100),
    **dict.fromkeys("हज़ार हजार হাজার હજાર వెయ్యి వేల ಸಾವಿರ ആയിരം ਹਜ਼ਾਰ ہزار".split(), 1000),
    **dict.fromkeys("लाख লক্ষ লাখ લાખ లక్ష ಲಕ್ಷ ലക്ഷം ਲੱਖ لاکھ".split(), 100000),
    **dict.fromkeys("करोड़ कोटी কোটি કરોડ కోటి ಕೋಟಿ കോടി ਕਰੋੜ کروڑ".split(), 10000000),
}
REGIONAL_UNITS = {
    word: n for n, words in enumerate([
        "एक এক એક ఒక ಒಂದು ഒരു ਇੱਕ ایک", "दो दोन দুই બે రెండు ಎರಡು രണ്ട് ਦੋ دو",
        "तीन তিন ત્રણ మూడు ಮೂರು മൂന്ന് ਤਿੰਨ تین", "चार চার ચાર నాలుగు ನಾಲ್ಕು നാല് ਚਾਰ چار",
        "पाँच पांच पाच পাঁচ પાંચ ఐదు ಐದು അഞ്ച് ਪੰਜ پانچ", "छह छः सहा ছয় છ ఆరు ಆರು ആറ് ਛੇ چھ",
        "सात সাত સાત ఏడు ಏಳು ഏഴ് ਸੱਤ سات", "आठ আট આઠ ఎనిమిది ಎಂಟು എട്ട് ਅੱਠ آٹھ",
        "नौ नऊ নয় નવ తొమ్మిది ಒಂಬತ್ತು ഒമ്പത് ਨੌਂ نو",
    ], 1) for word in words.split()
}
CURRENCY_WORDS = "रुपए रुपये रुपए रुपया টাকা રૂપિયા રૂપિયાં రూపాయలు ರೂಪಾಯಿ ರೂಪಾಯಿಗಳು രൂപ രൂപയാണ് ਰੁਪਏ روپے".split()


def money(text: str) -> int:
    value = normalized(text)
    value = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in value)
    if value in ZERO:
        return 0
    if "-" in value or re.search(r"\b(minus|negative)\b", value):
        raise InvalidFact("Negative amounts are not supported.")
    paise_match = re.fullmatch(r"(.+?)\s*(?:paise|paisa|பைசா|पैसे)", value)
    if paise_match:
        if re.search(r"rupees?|ரூபாய்|रुपये", paise_match[1]):
            raise InvalidFact("Please clarify the rupee and paise parts separately.")
        paise = Decimal(money(paise_match[1])) / 100
        if paise != paise.to_integral_value():
            raise InvalidFact("A fraction of one paise is not supported.")
        return int(paise)
    value = re.sub(
        r"(?:₹|\b(?:rs\.?|inr|rupees?|rupe[e]?s)\b|ரூபாய்|ரூபா|रुपये|रुपया)", " ", value
    ).strip()
    value = re.sub(r"(?:%s)$" % "|".join(map(re.escape, CURRENCY_WORDS)), "", value).strip()
    for suffix, multiplier in REGIONAL_SCALES.items():
        if value.endswith(suffix):
            prefix = value[:-len(suffix)].strip()
            if prefix == "":
                return multiplier * 100
            if prefix.isdecimal() or prefix in REGIONAL_UNITS:
                count = int(prefix) if prefix.isdecimal() else REGIONAL_UNITS[prefix]
                return money(str(count * multiplier))
    if value in REGIONAL_UNITS:
        return REGIONAL_UNITS[value] * 100
    for phrase in sorted(TAMIL_THOUSANDS, key=len, reverse=True):
        if value.startswith(phrase):
            rest = value[len(phrase) :].strip()
            remainder = money(rest) if rest else 0
            if remainder >= 100000:
                raise InvalidFact("Please clarify the combined amount.")
            return TAMIL_THOUSANDS[phrase] * 100 + remainder
    literal = re.findall(r"\d[\d,]*(?:\.\d+)?", value)
    if len(literal) == 1 and not re.fullmatch(r"\d[\d,]*(?:\.\d+)?", value):
        if re.search(r"\b(?:hundred|thousand|lakh|crore)\b|ஆயிர|லட்ச|கோடி|நூற", value):
            raise InvalidFact(
                "Please clarify the whole amount using digits or number words."
            )
        if re.search(r"\b(not|never|maybe|about|approximately|between|or)\b", value):
            raise InvalidFact(
                "Please clarify the amount without an approximation or negation."
            )
        if any(c.isalpha() and not c.isascii() for c in value):
            raise InvalidFact("Please clarify the whole amount using digits.")
        return money(literal[0])
    if re.fullmatch(r"\d[\d,]*(?:\.\d+)?", value):
        if "." in value and len(value.rsplit(".", 1)[1]) > 2:
            raise InvalidFact("Use an amount with at most two decimal places.")
        try:
            amount = Decimal(value.replace(",", "")) * 100
        except InvalidOperation as exc:
            raise InvalidFact("Please clarify that amount.") from exc
    else:
        tokens = value.replace("-", " ").split()
        tokens = [t for t in tokens if t not in ("and", "only", "மட்டும்")]
        if any(
            0 <= ONES.get(left, 100) < 10 and 0 <= ONES.get(right, 100) < 10
            for left, right in zip(tokens, tokens[1:])
        ):
            raise InvalidFact(
                "Please clarify the whole amount rather than separate digits."
            )
        total = current = 0
        if not tokens:
            raise InvalidFact("Please say the amount again.")
        for token in tokens:
            if token in SCALES:
                scale = SCALES[token]
                current = (current or 1) * scale
                if scale >= 1000:
                    total += current
                    current = 0
            elif token in ONES:
                current += ONES[token]
            else:
                raise InvalidFact("Please clarify the amount using rupees or digits.")
        amount = Decimal(total + current) * 100
    if amount < 0 or amount > 1_000_000_000 or amount != amount.to_integral_value():
        raise InvalidFact("That amount is outside the supported range.")
    return int(amount)


def payment_method(text: str) -> str:
    value = normalized(text)
    if any(
        t in value
        for t in (
            "gpay",
            "google pay",
            "phonepe",
            "paytm",
            "upi",
            "ஜிபே",
            "ஜி பே",
            "யுபிஐ",
        )
    ):
        return "upi"
    if value in {"নগদ", "रोख", "રોકડા", "నగదుగా", "నగదు", "ನಗದು", "പണമായി",
                  "ਨਕਦ", "نقد", "ரொக்கமாக", "ரொக்கமாகக்", "कैश", "ক্যাশ"}:
        return "cash"
    if any(t in value for t in ("cash", "கேஷ்", "பணம்", "ரொக்கம்", "नकद")):
        return "cash"
    if any(t in value for t in ("bank", "transfer", "வங்கி")):
        return "bank"
    raise InvalidFact("Was the payment cash, UPI or bank transfer?")


WEEKDAYS = [
    ("monday", "திங்கள்", "thingal"),
    ("tuesday", "செவ்வாய்", "sevvai"),
    ("wednesday", "புதன்", "budhan"),
    ("thursday", "வியாழன்", "viyazhan"),
    ("friday", "வெள்ளி", "velli", "शुक्रवार"),
    ("saturday", "சனி", "sani"),
    ("sunday", "ஞாயிறு", "nyayiru"),
]


def collection_date(text: str, reference: date) -> str:
    value = normalized(text)
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        if value in ("today", "இன்று", "inniku", "இன்னைக்கு", "आज"):
            parsed = reference
        elif value in ("tomorrow", "நாளை", "naalaiku", "நாளைக்கு", "कल"):
            parsed = reference + timedelta(days=1)
        else:
            for day, words in enumerate(WEEKDAYS):
                if any(word in value for word in words):
                    offset = (day - reference.weekday()) % 7
                    if offset == 0 and "next" not in value and "அடுத்த" not in value:
                        raise InvalidFact(
                            "Do you mean today or next week? Say the date as YYYY-MM-DD."
                        )
                    parsed = reference + timedelta(days=offset or 7)
                    break
            else:
                raise InvalidFact(
                    "Please say a weekday or enter the date as YYYY-MM-DD."
                )
    if parsed < reference:
        raise InvalidFact("The collection date is in the past. Please clarify it.")
    return parsed.isoformat()


def command_text(text: str) -> str:
    return normalized(text).rstrip(".!।۔").strip()


def positive_confirmation(text: str, language="en-IN") -> bool:
    from .voice_languages import GUIDES

    clean = command_text(text)
    if clean == normalized(GUIDES[language].confirm):
        return True
    if clean in {"சேமி", "பதிவு செய்", "சரி சேமி", "ஆம் சேமி", "सेव करो", "हाँ सेव करो"}:
        return True
    return bool(re.fullmatch(
        r"(?:(?:yes|okay|ok|seri|aama|haan)[, ]+)?(?:please )?(?:save|confirm)"
        r"(?: (?:it|this|please|pannidu|the record|and save))?", clean
    ))


def copied(value: str, evidence: str, text: str) -> bool:
    if not re.search(
        r"(?<!\w)" + re.escape(normalized(evidence)) + r"(?!\w)", normalized(text)
    ):
        return False
    # A copied 500 cannot match the middle of 1500.
    return bool(
        re.search(
            r"(?<!\w)" + re.escape(normalized(value)) + r"(?!\w)", normalized(evidence)
        )
    )
