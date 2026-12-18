from .base import ASRBackend

# Whisper language codes for the supported languages.
WHISPER_LANG = {"en": "en", "ta": "ta", "te": "te", "kn": "kn", "ml": "ml"}


class FasterWhisperBackend(ASRBackend):
    """CTranslate2 Whisper (pip install faster-whisper). Decodes webm/ogg/wav without ffmpeg."""
    name = "faster_whisper"

    def __init__(self, model_size="small", device="cpu", compute_type="int8"):
        self.model_size, self.device, self.compute_type = model_size, device, compute_type
        self._model = None

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
        return self._model

    def warm_up(self):
        self._load()

    def transcribe(self, path, language):
        lang = WHISPER_LANG.get(language) if language and language != "auto" else None
        segments, _info = self._load().transcribe(path, language=lang, vad_filter=True, beam_size=1)
        return " ".join(s.text.strip() for s in segments).strip()


class OpenAIWhisperBackend(ASRBackend):
    """Reference openai-whisper (pip install openai-whisper; needs ffmpeg on PATH)."""
    name = "whisper"

    def __init__(self, model_size="small"):
        self.model_size = model_size
        self._model = None

    def _load(self):
        if self._model is None:
            import whisper
            self._model = whisper.load_model(self.model_size)
        return self._model

    def warm_up(self):
        self._load()

    def transcribe(self, path, language):
        lang = WHISPER_LANG.get(language) if language and language != "auto" else None
        result = self._load().transcribe(path, language=lang, fp16=False)
        return result["text"].strip()
