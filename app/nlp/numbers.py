"""Spoken-number parsing for English, Tamil, Telugu, Kannada and Malayalam.

Digits (ASCII or native), single-word amounts ("aanooru" = 600, "ஐநூறு" = 500) and
composed amounts ("randu aayiram ainooru" = 2500, "ఐదు వందలు" = 500) are supported.
"""
import re
from dataclasses import dataclass
from typing import List

from .lexicon import Lexicon
from .text import tokens_with_spans

_DIGITS = re.compile(r"^(\d+)(k)?")


@dataclass
class NumberSpan:
    value: int
    start: int
    end: int


def _classify(tok: str, lex: Lexicon):
    t = tok.strip("-").lower()
    m = _DIGITS.match(t)
    if m and (len(m.group(0)) == len(t) or t[len(m.group(0)):] in ("rs", "rupees", "rupaai", "/-")):
        v = int(m.group(1)) * (1000 if m.group(2) else 1)
        return "D", v
    if m and m.group(2) is None and t[len(m.group(0)):].startswith("-"):
        return "D", int(m.group(1))
    if t in lex.num_words:
        return "W", lex.num_words[t]
    if t in lex.num_hundred:
        return "H", 100
    if t in lex.num_thousand:
        return "T", 1000
    return None, None


def _value(group) -> int:
    total, cur = 0, 0
    for kind, v in group:
        if kind in ("D", "W"):
            cur += v
        elif kind == "H":
            cur = (cur or 1) * 100
        elif kind == "T":
            total += (cur or 1) * 1000
            cur = 0
    return total + cur


def find_numbers(text: str, lex: Lexicon) -> List[NumberSpan]:
    """text must already be normalised (ASCII digits, punctuation removed)."""
    spans: List[NumberSpan] = []
    group: list = []
    gstart = gend = 0

    def flush():
        nonlocal group
        if group:
            spans.append(NumberSpan(_value(group), gstart, gend))
        group = []

    for tok, s, e in tokens_with_spans(text):
        kind, v = _classify(tok, lex)
        if kind is None:
            flush()
        elif kind == "D":                      # a digit string always starts a new number
            flush()
            group, gstart, gend = [(kind, v)], s, e
        elif kind == "W":
            if group and group[0][0] == "D" and len(group) == 1:
                flush()                        # "500 ainooru" are two numbers
            if not group:
                gstart = s
            group.append((kind, v))
            gend = e
        else:                                  # H / T multiplier; "aayiram" alone means 1000
            if not group:
                gstart = s
            group.append((kind, v))
            gend = e
    flush()
    return spans
