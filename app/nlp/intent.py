"""Deterministic intent scoring  S_i(T) = sum_k w(k) * I(k in T)   (paper Eq. 1-2).

w(k) = 2 for multi-word phrases and 1 for single words.
Tie-break priority: CREATE_JOB > LOG_PAYMENT > QUERY. UNKNOWN when every score is 0.
"""
from typing import Dict, Tuple

from .lexicon import Lexicon

PRIORITY = ["CREATE_JOB", "LOG_PAYMENT", "QUERY"]


def score_intents(text_lc: str, lex: Lexicon) -> Dict[str, int]:
    scores = {}
    for intent in PRIORITY:
        total = 0
        for _term, weight, rx in lex.intents.get(intent, []):
            if rx.search(text_lc):
                total += weight
        scores[intent] = total
    return scores


def classify(text_lc: str, lex: Lexicon) -> Tuple[str, Dict[str, int]]:
    scores = score_intents(text_lc, lex)
    best = max(scores.values())
    if best == 0:
        return "UNKNOWN", scores
    for intent in PRIORITY:          # priority resolves ties
        if scores[intent] == best:
            return intent, scores
    return "UNKNOWN", scores
