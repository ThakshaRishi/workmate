"""Slot extraction: Customer, Service, Parts, Amount (+ payment amount).

Missing slots are returned as None / [] and left blank for the worker to fill in on the
Job Card; the extractor never guesses.
"""
import re
import unicodedata
from typing import List, Optional

from .lexicon import Lexicon
from .numbers import NumberSpan, find_numbers
from .text import tokens_with_spans

_LATIN_TOKEN = re.compile(r"[A-Za-z]")


def _spans(rx_terms, text_lc):
    out = []
    for term, _w, rx in rx_terms:
        for m in rx.finditer(text_lc):
            out.append((m.start(), m.end(), term))
    return out


def find_service(text_lc: str, lex: Lexicon):
    """Longest matching service term wins."""
    best = None
    for sid, svc in lex.services.items():
        for term, _w, rx in svc["terms"]:
            m = rx.search(text_lc)
            if m and (best is None or len(term) > best[0]):
                best = (len(term), sid, m.start(), m.end())
    return best


def find_parts(text_lc: str, lex: Lexicon):
    found = []
    for pid, part in lex.parts.items():
        for _term, _w, rx in part["terms"]:
            m = rx.search(text_lc)
            if m:
                found.append((m.start(), pid, m.end()))
                break
    found.sort()
    return found


def link_payment_amounts(numbers: List[NumberSpan], text_lc: str, lex: Lexicon, max_gap: int = 30):
    """Pair each payment keyword with the nearest number (numbers before the verb win ties).
    Returns (linked, unlinked) lists of NumberSpan."""
    pay_spans = _spans(lex.payment_terms, text_lc)
    linked = set()
    for ps, pe, _t in sorted(pay_spans):
        best = None
        for i, n in enumerate(numbers):
            if i in linked:
                continue
            if n.end <= ps:
                gap, before = ps - n.end, 0
            elif n.start >= pe:
                gap, before = n.start - pe, 1
            else:
                continue
            if gap <= max_gap and (best is None or (gap, before) < best[0]):
                best = ((gap, before), i)
        if best:
            linked.add(best[1])
    return ([n for i, n in enumerate(numbers) if i in linked],
            [n for i, n in enumerate(numbers) if i not in linked])


def extract_customer(text_cs: str, text_lc: str, lex: Lexicon, masked: List[tuple]) -> Optional[str]:
    toks = tokens_with_spans(text_cs)

    def is_masked(s, e):
        return any(ms <= s and e <= me or (s < me and ms < e and (min(e, me) - max(s, ms)) >= (e - s) // 2 + 1)
                   for ms, me in masked)

    # 1. Romanised dative marker: Ramesh-ukku / Ramesh-ki / Ramesh-ge / Ramesh-inu
    for suf in lex.dative_suffixes:
        if suf.startswith("-") and _LATIN_TOKEN.search(suf):
            m = re.search(r"([^\s\-]+)" + re.escape(suf) + r"(?![A-Za-z])", text_cs, flags=re.I)
            if m:
                return _clean(m.group(1))
    # "gariki" style suffix without a hyphen on Latin text
    for suf in lex.dative_suffixes:
        s = suf.lstrip("-")
        if _LATIN_TOKEN.search(s) and len(s) >= 5:
            m = re.search(r"([^\s\-]+?)" + re.escape(s) + r"\b", text_cs, flags=re.I)
            if m and len(m.group(1)) >= 2:
                return _clean(m.group(1))
    # 2. English preposition marker: "for Ramesh"
    for pre in lex.dative_prefixes:
        m = re.search(r"\b" + re.escape(pre) + r"\s+([A-Za-z]{2,})", text_cs, flags=re.I)
        if m and m.group(1).lower() not in lex.stopwords:
            return _clean(m.group(1))
    # 3. native-script dative suffix on a token that is not a keyword
    for tok, s, e in toks:
        t = tok.strip("-")
        if _LATIN_TOKEN.search(t) or is_masked(s, e):
            continue
        for suf in lex.dative_suffixes:
            if not _LATIN_TOKEN.search(suf) and not suf.startswith("-") and t.endswith(suf) \
                    and len(t) - len(suf) >= 2:
                return _clean(_strip_native_suffix(t, suf))
    # 4. first remaining token (not a keyword / stopword / number); capitalised Latin preferred
    remaining = []
    for tok, s, e in toks:
        t = tok.strip("-")
        if len(t) < 2 or t.isdigit() or t.lower() in lex.stopwords or is_masked(s, e):
            continue
        remaining.append(t)
    for t in remaining:
        if _LATIN_TOKEN.search(t) and t[0].isupper():
            return _clean(t)
    return _clean(remaining[0]) if remaining else None


_VIRAMA = [(0x0B80, 0x0BFF, "\u0BCD"), (0x0C00, 0x0C7F, "\u0C4D"),
           (0x0C80, 0x0CFF, "\u0CCD"), (0x0D00, 0x0D7F, "\u0D4D")]


def _strip_native_suffix(token: str, suffix: str) -> str:
    """Remove a dative suffix; when the suffix began with a vowel sign (Tamil -ukku,
    Malayalam -inu) the name's final consonant lost its virama, so put it back."""
    stem = token[: -len(suffix)]
    if suffix and unicodedata.category(suffix[0]).startswith("M") and stem:
        cp = ord(stem[-1])
        for lo, hi, virama in _VIRAMA:
            if lo <= cp <= hi:
                return stem + virama
    return stem


def _clean(name: str) -> Optional[str]:
    name = name.strip(" -.,")
    if not name:
        return None
    return name.title() if _LATIN_TOKEN.search(name) else name


def extract_slots(text_cs: str, text_lc: str, intent: str, lex: Lexicon) -> dict:
    numbers = find_numbers(text_lc, lex)
    svc = find_service(text_lc, lex)
    parts = find_parts(text_lc, lex)

    masked = [(n.start, n.end) for n in numbers]
    if svc:
        masked.append((svc[2], svc[3]))
    masked += [(s, e) for s, pid, e in parts]
    for intent_name, terms in lex.intents.items():
        masked += [(s, e) for s, e, _t in _spans(terms, text_lc)]
    for sid, sv in lex.services.items():
        masked += [(s, e) for s, e, _t in _spans(sv["terms"], text_lc)]

    customer = extract_customer(text_cs, text_lc, lex, masked)

    linked, unlinked = link_payment_amounts(numbers, text_lc, lex)
    payment_amount, amount = None, None
    if intent == "CREATE_JOB":
        amount = unlinked[0].value if unlinked else None
        payment_amount = linked[0].value if linked else None
    elif intent == "LOG_PAYMENT":
        pick = linked[0] if linked else (numbers[0] if numbers else None)
        payment_amount = pick.value if pick else None
    return {
        "customer": customer,
        "service_id": svc[1] if svc else None,
        "parts_ids": [pid for _s, pid, _e in parts],
        "amount": amount,
        "payment_amount": payment_amount,
    }
