"""Transcript -> draft Job Card (intent + slots). No ML: runs in well under a millisecond."""
from typing import Optional

from .intent import classify
from .lexicon import LANGS, get_lexicon
from .slots import extract_slots
from .text import normalize


def _query_kind(text_lc: str, lex, customer: Optional[str]) -> str:
    if any(rx.search(text_lc) for _t, _w, rx in lex.query_month):
        return "MONTH"
    if any(rx.search(text_lc) for _t, _w, rx in lex.query_dues):
        return "DUES_LIST"
    return "BALANCE" if customer else "ASK_CUSTOMER"


def _parse_one(text: str, lang: str) -> dict:
    lex = get_lexicon(lang)
    text_cs = normalize(text)
    text_lc = text_cs.lower()
    if len(text_lc) != len(text_cs):          # exotic case-mapping; fall back to identical text
        text_lc = text_cs
    intent, scores = classify(text_lc, lex)
    slots = extract_slots(text_cs, text_lc, intent, lex)
    svc = lex.services.get(slots["service_id"]) if slots["service_id"] else None
    draft = {
        "language": lang,
        "transcript": text.strip(),
        "intent": intent,
        "scores": scores,
        "slots": {
            "customer": slots["customer"],
            "service_id": slots["service_id"],
            "service": svc["label"] if svc else None,
            "parts": [lex.parts[p]["label"] for p in slots["parts_ids"]],
            "parts_ids": slots["parts_ids"],
            "amount": slots["amount"],
            "payment_amount": slots["payment_amount"],
        },
        "recurrence_days": svc["recurrence_days"] if svc else None,
        "query": None,
    }
    if intent == "QUERY":
        kind = _query_kind(text_lc, lex, slots["customer"])
        if kind in ("DUES_LIST", "MONTH"):
            draft["slots"]["customer"] = None      # these queries are not about one customer
        draft["query"] = {"kind": kind}
    draft["missing"] = missing_fields(draft)
    return draft


def missing_fields(draft: dict) -> list:
    s, intent = draft["slots"], draft["intent"]
    miss = []
    if intent in ("CREATE_JOB", "LOG_PAYMENT") and not s["customer"]:
        miss.append("customer")
    if intent == "CREATE_JOB":
        if not s["service"] and not s.get("service_text"):
            miss.append("service")
        if s["amount"] is None:
            miss.append("amount")
    if intent == "LOG_PAYMENT" and s["payment_amount"] is None:
        miss.append("payment_amount")
    return miss


def parse_utterance(text: str, language: str = "en") -> dict:
    """language is one of en/ta/te/kn/ml, or 'auto' to pick whichever lexicon fits best."""
    if language == "auto":
        best = None
        for code in LANGS:
            d = _parse_one(text, code)
            strength = max(d["scores"].values())
            if best is None or strength > best[0]:
                best = (strength, d)
        return best[1]
    return _parse_one(text, language)
