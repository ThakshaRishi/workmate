"""Optional server-side text-to-speech through gTTS (needs internet). The browser's own
speechSynthesis is used first by the web client; this is the fallback."""
import io

GTTS_LANG = {"en": "en", "ta": "ta", "te": "te", "kn": "kn", "ml": "ml"}


def available() -> bool:
    import importlib.util
    return importlib.util.find_spec("gtts") is not None


def synthesize(text: str, lang: str) -> bytes:
    from gtts import gTTS
    buf = io.BytesIO()
    gTTS(text=text, lang=GTTS_LANG.get(lang, "en")).write_to_fp(buf)
    return buf.getvalue()
