from backend.app.speech_text import speech_text, tamil_number


def test_speech_amounts_keep_paise_and_indian_grouping():
    assert speech_text("₹1,500.75", "ta-IN") == "ஆயிரத்து ஐநூறு ரூபாய் எழுபத்து ஐந்து பைசா"
    assert speech_text("₹0.05", "ta-IN") == "பூஜ்யம் ரூபாய் ஐந்து பைசா"
    assert tamil_number(2350) == "இரண்டாயிரத்து முந்நூற்று ஐம்பது"
    assert tamil_number(100000) == "ஒரு லட்சம்"
    assert tamil_number(10000000) == "ஒரு கோடி"


def test_speech_dates_preserve_the_resolved_date():
    value = speech_text("2026-12-04. ₹2,350", "ta-IN")
    assert "நான்கு டிசம்பர் இரண்டாயிரத்து இருபத்து ஆறு" in value
    assert "இரண்டாயிரத்து முந்நூற்று ஐம்பது ரூபாய்" in value
    assert speech_text("₹250", "en-IN") == "rupees 250"
