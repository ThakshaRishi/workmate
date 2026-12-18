# WorkMate — detailed usage guide

WorkMate lets an independent electrician, plumber, carpenter or AC technician record a finished job by
**speaking one sentence**, checks what it heard on an editable **Job Card**, and only then writes it to a
ledger that tracks who owes what and when the next service visit is due.

This project implements the system described in the WorkMate IEEE paper, extended from Tamil/English to
**English, Tamil (தமிழ்), Telugu (తెలుగు), Kannada (ಕನ್ನಡ) and Malayalam (മലയാളം)**.

```
"Ramesh-ukku AC service panninen, 500 kuduthan"
        │  speech → text (Whisper, or the browser, or typed)
        ▼
 intent = CREATE_JOB   customer = Ramesh   service = AC service   payment = 500   (charge left blank)
        │  worker checks / edits the Job Card  ← mandatory verification step
        ▼
 ledger: balance, status (PENDING / PARTIAL / SETTLED / ADVANCE), 180-day AC-service reminder
```

## Quick start (VS Code)

You need **Python 3.10+** and VS Code with the *Python* extension.

1. `File → Open Folder…` and choose the `workmate` folder.
2. Open the terminal (Ctrl+Backtick) and set up once:
   - Windows: `scripts\setup.bat`
   - macOS / Linux: `bash scripts/setup.sh`
   
   (or run the task **Terminal → Run Task → 1. Setup**). VS Code will offer to use the new `.venv`; accept it.
3. Press **F5** (launch config *WorkMate: run server*) — or run `python run.py` in the terminal.
4. Open **http://127.0.0.1:8000**. Pick a language, tap a sample sentence, check the Job Card, confirm.

Run the tests with the **WorkMate: run tests** launch config, the Testing panel, or `python -m pytest`.

> The microphone only works on `localhost` or `https`. Use `127.0.0.1` / `localhost` in the address bar.

## Troubleshooting: "ModuleNotFoundError / No module named ..."

Almost always the packages were installed into one Python but VS Code or the terminal is running another.

1. Run `python envcheck.py` — it prints which Python is running and which packages are missing.
2. Run the setup script once (`scripts\setup.bat` or `bash scripts/setup.sh`). It creates `.venv` and installs everything.
3. In VS Code press `Ctrl+Shift+P` → **Python: Select Interpreter** → choose the one inside `.venv`
   (`.\.venv\Scripts\python.exe` on Windows). Then open a **new** terminal; it should show `(.venv)` at the prompt.
4. `python run.py` and the scripts now detect a missing package and switch to `.venv` automatically, or print the exact
   `pip install` line to run. `No module named 'app'` means you are not inside the `workmate` folder: open that folder itself in VS Code.
5. Windows PowerShell may block `activate`; run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or just use `python run.py`.
6. `faster_whisper` / `transformers` errors only appear if you chose a speech engine you did not install:
   leave `ASR_BACKEND=auto` (or use browser speech), or run `scripts\setup.bat --asr`.

### Speech recognition (optional, three ways)

The app works out of the box with **typed sentences** and the sample chips. For spoken input pick one:

| Option | How | Notes |
|---|---|---|
| **Browser speech** | Tick *Use browser speech recognition* (Chrome / Edge) | Zero install. Audio is processed by the browser vendor's cloud service. Needs internet. |
| **Whisper on your machine** | `scripts/setup.sh --asr` (or `setup.bat --asr`), then run as usual | Installs `faster-whisper`; the model downloads on first use (needs internet once). Audio stays on your machine and the recording is **deleted as soon as it is transcribed**. |
| **Language-specific models** | `pip install transformers torch`, set `INDIC_ASR_MODEL_TA` etc. in `.env` | For IndicWhisper-style fine-tunes from Hugging Face. Verify the model ids yourself. Needs ffmpeg. |

Tamil, Telugu, Kannada and Malayalam are much harder for Whisper than English. Start with
`WHISPER_MODEL=small`, use `medium` for better accuracy (slower, more RAM) and always rely on the Job Card.
Check a recording from the command line with `python scripts/transcribe_file.py clip.wav --lang ta`.

## What is implemented

| Paper component | Where |
|---|---|
| Voice capture, offline buffer, `client_tx_id` idempotency key | `web/app.js` (IndexedDB queue + auto-sync), `app/services.py` (`processed_tx`) |
| Speech recognition (Whisper; Indic models optional) | `app/asr/` |
| Deterministic intent scoring `S_i(T)=Σ w(k)·I(k⊆T)`, priority CREATE_JOB > LOG_PAYMENT > QUERY, UNKNOWN when all 0 | `app/nlp/intent.py` |
| Slots: Customer (dative markers `-ukku/-ki/-ge/-inu`, native suffixes), Service, Parts, Amount, spoken numerals | `app/nlp/slots.py`, `app/nlp/numbers.py` |
| Mandatory visual **Job Card** confirmation; blank fields are never guessed | `web/app.js` (`showDraft`) |
| Balance engine `C_c, P_c, B_c`, five statuses, receivables, advance absorption | `app/ledger.py` |
| Recurrence reminders (e.g. split-AC 180 days) | `app/services.py`, `app/nlp/lexicon/domain.json` |
| Voice queries: customer balance, dues list, monthly total | `app/services.py` (`answer_query`) |
| WhatsApp reminders opened with the text pre-filled; **the worker presses send** | `app/reminders.py`, `web/app.js` |
| Audio deleted right after transcription (`cleanup_job_audio`) | `app/main.py` |
| Spoken replies | browser `speechSynthesis`, optional gTTS fallback `app/tts.py` |

## Languages

Each language is one JSON file in `app/nlp/lexicon/` (intent phrases, dative suffixes, number words,
reminder and reply templates). Trade vocabulary (services, parts, recurrence intervals) is shared in
`domain.json`. Both Latin-script (romanised, as people type/say mixed speech) and native-script forms are included,
and English trade words ("capacitor", "AC service", "paid") work in every language.

Native-script input is normalised first (zero-width joiners removed, Tamil/Telugu/Kannada/Malayalam digits converted).
Use the language menu at the top of the page to switch both the interface and the spoken language.

**Please have native speakers review the lexicons and UI strings** (`app/nlp/lexicon/*.json`, `web/i18n.js`). They are
a careful starting set, not a finished vocabulary; real customers' phrasing will differ by district. Add words to the
JSON files, run the tests, and you are done. See `docs/ADDING_A_LANGUAGE.md` to add another language.

## Try the language pipeline without the server

```
python scripts/parse_cli.py "ரமேஷுக்கு ஏசி சர்வீஸ் பண்ணினேன், ஐநூறு கொடுத்தார்" --lang ta
python scripts/parse_cli.py "Ramesh entha ivvali?" --lang te
python scripts/parse_cli.py "ರಮೇಶ್ ಎಷ್ಟು ಕೊಡಬೇಕು?" --lang kn
```

## Project layout

```
app/
  main.py            FastAPI app + routes          ledger.py     balance engine
  services.py        confirm / queries / WhatsApp  models.py     SQLAlchemy tables
  nlp/               intent, slots, numbers, lexicon/*.json
  asr/               faster-whisper, openai-whisper, Indic (HF) back ends
web/                 browser client (no build step): index.html, app.js, i18n.js, styles.css
tests/               pytest: numbers, NLP (all languages), ledger, API, privacy
scripts/             setup, parse_cli, transcribe_file, seed_demo
data/                SQLite database is created here (workmate.db)
.vscode/             F5 launch configs, tasks, recommended extensions
```

## HTTP API (all under `/api`)

`POST /transcribe` (audio) · `POST /parse` (text) · `POST /confirm` · `GET /customers` · `GET /customers/{id}` ·
`GET /dues` · `GET /summary?month=YYYY-MM` · `GET /reminders` · `POST /reminders/{id}/status` ·
`POST /jobs/{id}/cancel` · `GET /health` · `GET /languages` · `POST /demo/seed`.
Interactive docs: **http://127.0.0.1:8000/docs**.

## Configuration

Copy `.env.example` to `.env`. Everything is optional (ASR back end, Whisper model size, country code for WhatsApp links…).

## Honest limitations

* This is a research prototype. The paper's Flutter app is replaced by a **browser app** so it runs from VS Code
  with no mobile SDK; it has the same flow (record → Job Card → confirm), an offline queue and works on a phone browser too.
* Speech recognition quality for the four south Indian languages has **not** been measured here; the paper's evaluation
  (WER/CER, slot F1, 21-day pilot) still has to be run. The test suite checks the language rules, not ASR accuracy.
* The rule-based extractor is deliberately simple: unusual phrasing leaves fields blank for the worker to fill in.
  Customer names typed in a different script from the stored one are not transliterated (the worker can edit the name).
* A job spoken together with a payment ("…500 kuduthan") fills the *payment* field; the job charge is left blank
  and highlighted so the worker enters it (the paper's "no speculative guesses" rule).
* Amounts are whole rupees. SQLite is used for both prototype and tests; use a server database for real deployments.
* Nothing is ever sent automatically. WhatsApp reminders only open WhatsApp with a draft.
