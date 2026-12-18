"""Check speech recognition on an audio file (wav/mp3/webm):
    python scripts/transcribe_file.py clip.wav --lang ta
Prints the transcript and the parsed Job Card draft.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import envcheck  # noqa: E402

envcheck.ensure()
from app import asr  # noqa: E402
from app.nlp import parse_utterance  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("audio")
ap.add_argument("--lang", default="ta")
a = ap.parse_args()
text = asr.backend_for(a.lang).transcribe(a.audio, a.lang)
print("TRANSCRIPT:", text)
print(json.dumps(parse_utterance(text, a.lang), ensure_ascii=False, indent=2))
