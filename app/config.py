"""Settings, read from environment variables (and an optional .env file)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


class Settings:
    def __init__(self):
        self.db_url = os.getenv("WORKMATE_DB_URL", f"sqlite:///{ROOT / 'data' / 'workmate.db'}")
        self.tmp_dir = Path(os.getenv("WORKMATE_TMP_DIR", str(ROOT / "data" / "tmp_audio")))
        # ASR: auto | faster_whisper | whisper | indic | none
        self.asr_backend = os.getenv("ASR_BACKEND", "auto").lower()
        self.whisper_model = os.getenv("WHISPER_MODEL", "small")      # tiny/base/small/medium
        self.whisper_device = os.getenv("WHISPER_DEVICE", "cpu")
        self.whisper_compute = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
        self.asr_preload = os.getenv("ASR_PRELOAD", "0") == "1"
        # Optional language-specific Hugging Face models used when ASR_BACKEND=indic (or auto + installed).
        self.indic_models = {
            "ta": os.getenv("INDIC_ASR_MODEL_TA", ""),
            "te": os.getenv("INDIC_ASR_MODEL_TE", ""),
            "kn": os.getenv("INDIC_ASR_MODEL_KN", ""),
            "ml": os.getenv("INDIC_ASR_MODEL_ML", ""),
        }
        self.default_country_code = os.getenv("DEFAULT_COUNTRY_CODE", "91")
        self.enable_server_tts = os.getenv("ENABLE_SERVER_TTS", "1") == "1"


def get_settings() -> Settings:
    return Settings()
