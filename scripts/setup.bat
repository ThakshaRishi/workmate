@echo off
rem Windows:  scripts\setup.bat [--asr]
cd /d "%~dp0\.."
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if "%1"=="--asr" (pip install -r requirements-asr.txt) else (pip install -r requirements.txt)
pip install -r requirements-dev.txt
echo Done. Run:  python run.py   then open http://127.0.0.1:8000
