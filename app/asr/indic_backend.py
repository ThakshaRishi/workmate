from .base import ASRBackend, ASRUnavailable


class IndicBackend(ASRBackend):
    """Language-specific Whisper fine-tunes from Hugging Face (IndicWhisper-style).

    Set INDIC_ASR_MODEL_TA / _TE / _KN / _ML to a Hugging Face model id. Requires:
    pip install transformers torch (and ffmpeg for decoding webm/mp3).
    Languages without a configured model raise ASRUnavailable.
    """
    name = "indic"

    def __init__(self, models: dict):
        self.models = {k: v for k, v in models.items() if v}
        self._pipes = {}

    def _pipe(self, language):
        model = self.models.get(language)
        if not model:
            raise ASRUnavailable(f"No Indic ASR model configured for '{language}'")
        if language not in self._pipes:
            from transformers import pipeline
            self._pipes[language] = pipeline("automatic-speech-recognition", model=model,
                                             chunk_length_s=30, device=-1)
            try:
                self._pipes[language].model.config.forced_decoder_ids = (
                    self._pipes[language].tokenizer.get_decoder_prompt_ids(language=language, task="transcribe"))
            except Exception:
                pass
        return self._pipes[language]

    def transcribe(self, path, language):
        return self._pipe(language)(path)["text"].strip()
