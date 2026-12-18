"""Text normalisation shared by every language."""
import re
import unicodedata

# Native digits -> ASCII digits (Tamil, Telugu, Kannada, Malayalam, Devanagari).
_DIGIT_RANGES = [0x0BE6, 0x0C66, 0x0CE6, 0x0D66, 0x0966]
_DIGIT_MAP = {}
for _start in _DIGIT_RANGES:
    for _i in range(10):
        _DIGIT_MAP[chr(_start + _i)] = str(_i)

_PUNCT = re.compile(r"[,;:!?()\"'\[\]{}|।॥“”‘’…]+|\.(?!\d)")
_DIGIT_COMMA = re.compile(r"(?<=\d),(?=\d{3}\b)")


def normalize(text: str) -> str:
    """NFC, drop zero-width joiners, ASCII digits, '1,200' -> '1200', punctuation -> spaces.

    Case is preserved (use .lower() for matching) so proper names keep their capitals.
    """
    if not text:
        return ""
    t = unicodedata.normalize("NFC", text)
    t = t.replace("‌", "").replace("‍", "").replace(" ", " ")
    t = "".join(_DIGIT_MAP.get(c, c) for c in t)
    t = _DIGIT_COMMA.sub("", t)
    t = t.replace("₹", " ")
    t = _PUNCT.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def tokens_with_spans(text: str):
    """Whitespace tokens with (start, end) offsets."""
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", text)]
