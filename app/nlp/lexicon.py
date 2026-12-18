"""Loads the per-language JSON lexicons and the shared trade vocabulary."""
import functools
import json
import re
from pathlib import Path

LEX_DIR = Path(__file__).parent / "lexicon"
LANGS = ["en", "ta", "te", "kn", "ml"]
_LATIN = re.compile(r"^[a-z0-9/ \-]+$")


def term_regex(term: str):
    """Latin terms must match on word boundaries; native-script terms match as substrings
    (these languages attach suffixes directly to words)."""
    term = term.lower()
    esc = re.escape(term)
    if _LATIN.match(term):
        return re.compile(r"(?<![a-z0-9])" + esc + r"(?![a-z0-9])")
    return re.compile(esc)


class Lexicon:
    def __init__(self, code: str, raw: dict, domain: dict):
        self.code = code
        self.raw = raw
        self.name = raw["name"]
        self.native = raw["native"]
        self.bcp47 = raw["bcp47"]
        self.whisper = raw["whisper"]
        self.templates = raw["templates"]
        self.status_labels = raw["status_labels"]
        self.samples = raw["samples"]
        self.stopwords = {w.lower() for w in raw.get("stopwords", [])}

        def compile_terms(terms):
            seen, out = set(), []
            for t in terms:
                t = t.lower().strip()
                if t and t not in seen:
                    seen.add(t)
                    out.append((t, 2 if " " in t else 1, term_regex(t)))
            return out

        intents = {k: list(v) for k, v in raw["intents"].items()}
        self.query_dues = compile_terms(raw.get("query_dues", []))
        self.query_month = compile_terms(raw.get("query_month", []))
        # query_dues / query_month phrases are also QUERY evidence
        intents["QUERY"] = intents["QUERY"] + raw.get("query_dues", []) + raw.get("query_month", [])
        self.intents = {k: compile_terms(v) for k, v in intents.items()}
        self.payment_terms = compile_terms(raw["intents"]["LOG_PAYMENT"])

        self.dative_suffixes = sorted(
            [d.lower() for d in raw.get("dative", []) if not d.endswith(" ")], key=len, reverse=True)
        self.dative_prefixes = [d.strip().lower() for d in raw.get("dative", []) if d.endswith(" ")]

        nums = raw["numbers"]
        self.num_words = {k.lower(): v for k, v in nums["words"].items()}
        self.num_hundred = {w.lower() for w in nums.get("hundred", [])}
        self.num_thousand = {w.lower() for w in nums.get("thousand", [])}

        def domain_terms(entry):
            terms = list(entry["terms"].get("all", [])) + list(entry["terms"].get(code, []))
            return compile_terms(terms)

        self.services = {}
        for sid, s in domain["services"].items():
            self.services[sid] = {
                "id": sid,
                "label": s["label"].get(code) or s["label"]["en"],
                "label_en": s["label"]["en"],
                "recurrence_days": s.get("recurrence_days"),
                "terms": domain_terms(s),
            }
        self.parts = {}
        for pid, p in domain["parts"].items():
            self.parts[pid] = {"id": pid, "label": p["label"], "terms": domain_terms(p)}


@functools.lru_cache(maxsize=1)
def _domain():
    return json.loads((LEX_DIR / "domain.json").read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=None)
def get_lexicon(code: str) -> Lexicon:
    if code not in LANGS:
        raise KeyError(f"Unsupported language '{code}'. Supported: {', '.join(LANGS)}")
    raw = json.loads((LEX_DIR / f"{code}.json").read_text(encoding="utf-8"))
    return Lexicon(code, raw, _domain())


def all_lexicons():
    return [get_lexicon(c) for c in LANGS]


def service_label(service_id: str, lang: str) -> str:
    lex = get_lexicon(lang if lang in LANGS else "en")
    s = lex.services.get(service_id)
    return s["label"] if s else service_id


def recurrence_for(service_id: str):
    s = get_lexicon("en").services.get(service_id)
    return s["recurrence_days"] if s else None


def language_info():
    return [{"code": l.code, "name": l.name, "native": l.native, "bcp47": l.bcp47,
             "samples": l.samples} for l in all_lexicons()]
