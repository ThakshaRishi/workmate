import pytest

from app.nlp import parse_utterance
from app.nlp.lexicon import all_lexicons

PAPER_EXAMPLE = "Ramesh-ukku AC service panninen, 500 kuduthan"


def test_paper_example():
    d = parse_utterance(PAPER_EXAMPLE, "ta")
    assert d["intent"] == "CREATE_JOB"                     # CREATE_JOB outranks LOG_PAYMENT
    s = d["slots"]
    assert s["customer"] == "Ramesh" and s["service_id"] == "ac_service"
    assert s["payment_amount"] == 500 and s["amount"] is None
    assert d["missing"] == ["amount"] and d["recurrence_days"] == 180


def test_intent_scores_follow_paper_weights():
    d = parse_utterance(PAPER_EXAMPLE, "ta")
    # "service panninen" (2, multi-word) + "panninen" (1) vs "kuduthan" (1)
    assert d["scores"]["CREATE_JOB"] == 3
    assert d["scores"]["LOG_PAYMENT"] == 1


def test_unknown_and_missing_slots_left_blank():
    d = parse_utterance("hello how are you", "en")
    assert d["intent"] == "UNKNOWN"
    d = parse_utterance("service done 500", "en")
    assert d["slots"]["customer"] is None and "customer" in d["missing"]


def test_job_with_separate_charge_and_payment():
    d = parse_utterance("Mani-ukku wiring panninen, 800 rupees, 500 kuduthan", "ta")
    assert d["slots"]["amount"] == 800 and d["slots"]["payment_amount"] == 500


def test_parts_are_collected():
    d = parse_utterance("Ramesh-ukku capacitor maathinen 1200", "ta")
    assert d["slots"]["parts_ids"] == ["capacitor"] and d["slots"]["amount"] == 1200


@pytest.mark.parametrize("lex", all_lexicons(), ids=lambda l: l.code)
def test_every_sample_phrase_parses(lex):
    """Each bundled sample must give a recognised intent and (except dues questions) a customer."""
    for sample in lex.samples:
        d = parse_utterance(sample, lex.code)
        assert d["intent"] != "UNKNOWN", sample
        if d["intent"] == "QUERY" and d["query"]["kind"] in ("DUES_LIST", "MONTH"):
            continue                       # not about one customer
        assert d["slots"]["customer"], sample


@pytest.mark.parametrize("code,text,intent", [
    ("ta", "ரமேஷுக்கு ஏசி சர்வீஸ் பண்ணினேன், ஐநூறு கொடுத்தார்", "CREATE_JOB"),
    ("te", "రమేష్‌కి ఏసీ సర్వీస్ చేశాను, ఐదు వందలు ఇచ్చారు", "CREATE_JOB"),
    ("kn", "ರಮೇಶ್‌ಗೆ ಎಸಿ ಸರ್ವಿಸ್ ಮಾಡಿದೆ, ಐನೂರು ಕೊಟ್ಟರು", "CREATE_JOB"),
    ("ml", "രമേഷിന് എസി സർവീസ് ചെയ്തു, അഞ്ഞൂറ് തന്നു", "CREATE_JOB"),
])
def test_native_script_job(code, text, intent):
    d = parse_utterance(text, code)
    assert d["intent"] == intent
    assert d["slots"]["service_id"] == "ac_service"
    assert d["slots"]["payment_amount"] == 500
    assert d["slots"]["customer"].startswith("ரமே") or d["slots"]["customer"][:2] in ("రమ", "ರಮ", "രമ")


def test_native_digits_and_zwnj_are_normalised():
    d = parse_utterance("ரமேஷ் ௩௦௦ கொடுத்தார்", "ta")
    assert d["intent"] == "LOG_PAYMENT" and d["slots"]["payment_amount"] == 300


def test_query_kinds():
    assert parse_utterance("Ramesh evlo kudukanum", "ta")["query"]["kind"] == "BALANCE"
    assert parse_utterance("Who owes me money", "en")["query"]["kind"] == "DUES_LIST"
    assert parse_utterance("this month total", "en")["query"]["kind"] == "MONTH"


def test_auto_language_selection():
    assert parse_utterance("ரமேஷ் ௩௦௦ கொடுத்தார்", "auto")["language"] == "ta"
    assert parse_utterance("రమేష్ ఎంత ఇవ్వాలి", "auto")["language"] == "te"
