"""Speech-recognition back ends. Everything is optional: with no ASR installed the app still
works through typed text or the browser's own speech recognition."""
import threading
from typing import Optional

from ..config import get_settings
from .base import ASRBackend, ASRUnavailable

_lock = threading.Lock()
_cache: dict = {}


def _build(name: str):
    s = get_settings()
    if name == "faster_whisper":
        from .whisper_backend import FasterWhisperBackend
        return FasterWhisperBackend(s.whisper_model, s.whisper_device, s.whisper_compute)
    if name == "whisper":
        from .whisper_backend import OpenAIWhisperBackend
        return OpenAIWhisperBackend(s.whisper_model)
    if name == "indic":
        from .indic_backend import IndicBackend
        return IndicBackend(s.indic_models)
    raise ASRUnavailable(f"Unknown ASR backend '{name}'")


def _module_available(mod: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(mod) is not None


def default_backend_name() -> str:
    s = get_settings()
    if s.asr_backend != "auto":
        return s.asr_backend
    if _module_available("faster_whisper"):
        return "faster_whisper"
    if _module_available("whisper"):
        return "whisper"
    return "none"


def backend_for(language: str) -> ASRBackend:
    """Pick a backend for a language. IndicWhisper-style models are used for ta/te/kn/ml when
    configured (INDIC_ASR_MODEL_*), everything else goes to the general Whisper backend."""
    s = get_settings()
    name = default_backend_name()
    if name == "none":
        raise ASRUnavailable("No speech-recognition engine is installed. "
                             "Run: pip install -r requirements-asr.txt (or type the sentence).")
    if s.asr_backend in ("auto", "indic") and s.indic_models.get(language) and _module_available("transformers"):
        name = "indic"
    with _lock:
        if name not in _cache:
            _cache[name] = _build(name)
        return _cache[name]


def status() -> dict:
    name = default_backend_name()
    return {"backend": name, "available": name != "none", "model": get_settings().whisper_model}


def preload():
    try:
        backend_for("en").warm_up()
    except Exception:       # pragma: no cover - best effort
        pass
