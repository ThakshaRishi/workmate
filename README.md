# WorkMate: A Voice-First Multilingual Service Ledger for Tradespeople

A voice-first assistant that lets independent electricians, plumbers and AC technicians record jobs and payments by speaking one sentence in English, Tamil, Telugu, Kannada or Malayalam, and keeps a verified ledger of who owes what.

## About

WorkMate is a project that lets a tradesperson record a finished job by speaking a single sentence instead of writing in a notebook. The sentence is converted to text, and a rule-based natural language processing module identifies the intent (new job, payment, or query) and extracts the customer, service, parts and amount. The worker then checks the result on an editable **Job Card**; nothing is saved until it is confirmed, and fields that were not understood are left blank rather than guessed.

Traditional paper ledgers are slow, easily lost and make it hard to know which customers still owe money or when a service is due again. Existing apps assume typing and English. WorkMate overcomes this with a spoken interface for **English, Tamil, Telugu, Kannada and Malayalam**, an automatic balance engine, recurring-service reminders (for example a 180-day split-AC service) and ready-to-send WhatsApp messages.

## Features

* Voice or typed input in English, Tamil (தமிழ்), Telugu (తెలుగు), Kannada (ಕನ್ನಡ) and Malayalam (മലയാളം), in native script or romanised.
* Rule-based intent scoring (create job, log payment, query) with deterministic, explainable results.
* Mandatory worker-verified Job Card; missing fields are never guessed.
* Balance engine with statuses: pending, partial, settled and advance.
* Voice queries such as "how much does Ramesh owe?", "who owes me money?" and "this month's total".
* Recurrence reminders and WhatsApp messages that the worker sends (never sent automatically).
* Offline buffering in the browser with idempotent sync, so a job is never recorded twice.
* Privacy: audio is deleted immediately after transcription.
* A framework-based application (FastAPI + SQLAlchemy + SQLite) with a REST API, ready for deployment.
* Lexicon-driven design: a new language is added with one JSON file.

## Requirements

* **Operating System:** Windows 10/11, macOS or Ubuntu (64-bit).
* **Development Environment:** Python 3.10 or later.
* **Web Framework:** FastAPI, Uvicorn, Pydantic, python-multipart.
* **Database:** SQLAlchemy 2 with SQLite (can be switched to PostgreSQL/MySQL through `WORKMATE_DB_URL`).
* **Speech Recognition (optional):** faster-whisper (or openai-whisper, or Hugging Face Indic models); the browser's built-in speech recognition can be used instead.
* **Text to Speech (optional):** browser speech synthesis, or gTTS.
* **Testing:** pytest and httpx.
* **Version Control:** Git and GitHub.
* **IDE:** Visual Studio Code with the Python extension (launch, task and test configuration included in `.vscode/`).

## Getting Started

```bash
# 1. Set up once (creates .venv and installs packages)
scripts\setup.bat            # Windows (PowerShell: .\scripts\setup.bat)
bash scripts/setup.sh        # macOS / Linux

# 2. Run
python run.py                # or press F5 in VS Code

# 3. Open http://127.0.0.1:8000

# Run the tests
python -m pytest
```

Add `--asr` to the setup script to install Whisper speech recognition. If you see "module not found" errors, run `python envcheck.py`. See [docs/USAGE.md](docs/USAGE.md) for the detailed guide and [docs/ADDING_A_LANGUAGE.md](docs/ADDING_A_LANGUAGE.md) to add a language.

## System Architecture

```mermaid
flowchart LR
    A[Worker speaks / types] --> B[Browser client<br/>offline queue, client_tx_id]
    B -->|audio| C[ASR: Whisper / Indic model<br/>audio deleted after use]
    B -->|text| D
    C --> D[Rule-based NLP<br/>intent scoring + slot extraction<br/>en / ta / te / kn / ml lexicons]
    D --> E[Job Card<br/>worker verifies and edits]
    E -->|confirm| F[(SQLite ledger<br/>customers, jobs, payments, reminders)]
    F --> G[Balance engine<br/>Bc = Cc - Pc, status, receivables]
    F --> H[Reminders + WhatsApp link<br/>worker presses send]
    G --> I[Dues list, customer balance, monthly summary]
```

The intent score is `S_i(T) = Σ w(k)·I(k ⊆ T)`, where multi-word phrases weigh 2 and single words weigh 1. The priority on ties is CREATE_JOB, then LOG_PAYMENT, then QUERY; if every score is 0 the intent is UNKNOWN.

## Output

**Output 1 - Job Card from a spoken Tamil sentence.** The customer, service and payment are extracted; the job charge is left blank and highlighted for the worker to fill.

![Job Card in Tamil](docs/screenshots/job-card-tamil.png)

**Output 2 - Dues list with balance status and WhatsApp reminder button.**

![Dues list](docs/screenshots/dues.png)

**Output 3 - A balance query answered in Malayalam.**

![Malayalam query](docs/screenshots/query-malayalam.png)

**Test results:** 51 automated tests pass (number parsing, intent and slot extraction in all five languages, balance engine, and API behaviour). Speech-recognition accuracy (WER/CER) and slot F1 on real recordings have not yet been measured; add them here after your evaluation.

## Results and Impact

WorkMate shows that a simple, transparent, rule-based pipeline together with a mandatory verification step can make record keeping practical for tradespeople who work in regional languages and rarely type. Because the lexicons are plain JSON files, the system supports five languages today and can be extended to more without changing the code.

The project serves as a foundation for future work: better recognition of regional accents, learned (neural) slot extraction trained on real utterances, a native mobile client, and a field pilot with working tradespeople.

## Project Structure

```
app/        FastAPI backend: NLP (intent, slots, numbers, lexicons), ASR, ledger, services
web/        Browser client (HTML, CSS, JavaScript)
tests/      Automated tests
scripts/    Setup, command-line parser, demo data
docs/       Usage guide, adding a language, screenshots
.vscode/    VS Code launch and task configuration
```

## Articles published / References

1. A. Radford, J. W. Kim, T. Xu, G. Brockman, C. McLeavy, and I. Sutskever, "Robust Speech Recognition via Large-Scale Weak Supervision," arXiv:2212.04356, 2022.
2. T. Rishi, D. R., and P. Hemavathy, "WorkMate" IEEE-format paper, Saveetha Engineering College. *(Replace with the full citation and DOI of your paper.)*
3. N. S. Gupta, S. K. Rout, S. Barik, R. R. Kalangi, and B. Swampa, "Enhancing Heart Disease Prediction Accuracy Through Hybrid Machine Learning Methods," EAI Endorsed Trans IoT, vol. 10, Mar. 2024. *(Remove if not relevant to your work.)*

## Authors

Thaksha Rishi and Dharsan R. Supervisor: Dr. Hemavathy P.

## License

Released under the [MIT License](LICENSE).
