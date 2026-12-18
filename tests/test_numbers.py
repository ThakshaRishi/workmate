import pytest

from app.nlp.lexicon import get_lexicon
from app.nlp.numbers import find_numbers
from app.nlp.text import normalize

CASES = [
    ("en", "paid 500", [500]),
    ("en", "paid five hundred", [500]),
    ("en", "two thousand five hundred", [2500]),
    ("en", "fifteen hundred", [1500]),
    ("en", "paid ₹1,200 and 300", [1200, 300]),
    ("en", "5k", [5000]),
    ("ta", "aanooru kuduthan", [600]),                      # value used in the paper
    ("ta", "aayiram", [1000]),
    ("ta", "randu aayiram ainooru", [2500]),
    ("ta", "ஐநூறு கொடுத்தார்", [500]),
    ("ta", "௫௦௦ கொடுத்தார்", [500]),                         # Tamil digits
    ("te", "ఐదు వందలు", [500]),
    ("te", "రెండు వేలు", [2000]),
    ("kn", "ಐನೂರು", [500]),
    ("kn", "ಮೂರು ಸಾವಿರ", [3000]),
    ("ml", "അഞ്ഞൂറ്", [500]),
    ("ml", "രണ്ടായിരം", [2000]),
    ("ml", "൩൦൦", [300]),                                    # Malayalam digits
]


@pytest.mark.parametrize("lang,text,expected", CASES)
def test_numbers(lang, text, expected):
    got = [n.value for n in find_numbers(normalize(text).lower(), get_lexicon(lang))]
    assert got == expected
