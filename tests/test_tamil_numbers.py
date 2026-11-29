import pytest
from backend.app.normalization import money, InvalidFact


def test_native_tamil_spelled_amounts_are_exact():
    assert money("இரண்டாயிரத்து முந்நூற்று ஐம்பது ரூபாய்") == 235000
    assert money("நானூற்று ஐம்பது") == 45000
    assert money("இருபதாயிரம்") == 2000000
    assert money("இரண்டாயிரத்து 350") == 235000


def test_unparsed_scale_cannot_drop_most_of_the_amount():
    with pytest.raises(InvalidFact):
        money("one thousand 350")


@pytest.mark.parametrize(
    "text", ["one four hundred", "two three five zero", "இரண்டு மூன்று ஐந்து"]
)
def test_digit_sequences_are_clarified_instead_of_added(text):
    with pytest.raises(InvalidFact):
        money(text)
