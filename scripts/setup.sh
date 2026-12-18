#!/usr/bin/env bash
# macOS / Linux:  bash scripts/setup.sh [--asr]
set -e
cd "$(dirname "$0")/.."
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
if [ "$1" = "--asr" ]; then pip install -r requirements-asr.txt; else pip install -r requirements.txt; fi
pip install -r requirements-dev.txt
echo "Done. Run:  python run.py   then open http://127.0.0.1:8000"
