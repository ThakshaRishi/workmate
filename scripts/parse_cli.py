"""Try the language pipeline without the server:
    python scripts/parse_cli.py "Ramesh-ukku AC service panninen, 500 kuduthan" --lang ta
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.nlp import parse_utterance  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("text")
ap.add_argument("--lang", default="en", help="en | ta | te | kn | ml | auto")
a = ap.parse_args()
print(json.dumps(parse_utterance(a.text, a.lang), ensure_ascii=False, indent=2))
