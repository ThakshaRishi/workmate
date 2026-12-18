"""FastAPI application: JSON API under /api and the web client served from /."""
import os
import tempfile
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import __version__, asr, ledger, services, tts
from .config import ROOT, get_settings
from .db import Database
from .models import Customer, Job, Payment, Reminder
from .nlp import parse_utterance
from .nlp.lexicon import LANGS, get_lexicon, language_info, service_label
from .schemas import ConfirmIn, CustomerPatch, ParseIn, StatusIn


def cleanup_job_audio(path: Optional[str]) -> None:
    """Privacy rule from the paper: audio is deleted as soon as transcription is done."""
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def create_app(db_url: Optional[str] = None) -> FastAPI:
    settings = get_settings()
    if db_url:
        settings.db_url = db_url
    if settings.db_url.startswith("sqlite:///"):
        Path(settings.db_url.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)
    settings.tmp_dir.mkdir(parents=True, exist_ok=True)
    database = Database(settings.db_url)
    database.create_all()

    @asynccontextmanager
    async def lifespan(_app):
        if settings.asr_preload:
            threading.Thread(target=asr.preload, daemon=True).start()
        yield

    app = FastAPI(title="WorkMate", version=__version__, lifespan=lifespan)
    app.state.db = database
    get_db = database.session

    def check_lang(language: str) -> str:
        if language != "auto" and language not in LANGS:
            raise HTTPException(422, f"language must be one of {', '.join(LANGS)} or 'auto'")
        return language

    # ------------------------------------------------------------ meta
    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": __version__, "asr": asr.status(),
                "tts_server": settings.enable_server_tts and tts.available(), "languages": LANGS}

    @app.get("/api/languages")
    def languages():
        return language_info()

    @app.get("/api/services")
    def list_services(lang: str = "en"):
        lex = get_lexicon(lang if lang in LANGS else "en")
        return [{"id": s["id"], "label": s["label"], "recurrence_days": s["recurrence_days"]}
                for s in lex.services.values()]

    # ------------------------------------------------------------ capture
    @app.post("/api/transcribe")
    async def transcribe(audio: UploadFile = File(...), client_tx_id: str = Form(...),
                         language: str = Form("en"), db: Session = Depends(get_db)):
        language = check_lang(language)
        prior = services.stored(db, client_tx_id, "transcribe")
        if prior:
            return prior                                  # retried upload: no second ASR run
        try:
            engine = asr.backend_for("en" if language == "auto" else language)
        except asr.ASRUnavailable as e:
            raise HTTPException(503, {"code": "asr_unavailable", "message": str(e)})
        suffix = Path(audio.filename or "clip.webm").suffix or ".webm"
        fd, path = tempfile.mkstemp(suffix=suffix, dir=settings.tmp_dir)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(await audio.read())
            try:
                transcript = engine.transcribe(path, None if language == "auto" else language)
            except asr.ASRUnavailable as e:
                raise HTTPException(503, {"code": "asr_unavailable", "message": str(e)})
        finally:
            cleanup_job_audio(path)                       # delete the recording immediately
        if not transcript:
            raise HTTPException(422, {"code": "empty_transcript", "message": "No speech was recognised."})
        draft = services.enrich_draft(db, parse_utterance(transcript, language), client_tx_id)
        services.store(db, client_tx_id, "transcribe", draft)
        return draft

    @app.post("/api/parse")
    def parse(body: ParseIn, db: Session = Depends(get_db)):
        language = check_lang(body.language)
        prior = services.stored(db, body.client_tx_id, "transcribe")
        if prior:
            return prior
        draft = services.enrich_draft(db, parse_utterance(body.text, language), body.client_tx_id)
        services.store(db, body.client_tx_id, "transcribe", draft)
        return draft

    @app.post("/api/confirm")
    def confirm(body: ConfirmIn, db: Session = Depends(get_db)):
        return services.confirm(db, body)

    # ------------------------------------------------------------ ledger views
    @app.get("/api/customers")
    def customers(q: str = "", lang: str = "en", db: Session = Depends(get_db)):
        lang = lang if lang in LANGS else "en"
        rows = db.scalars(select(Customer).order_by(Customer.name)).all()
        if q:
            rows = [c for c in rows if q.casefold() in c.name.casefold()]
        return [ledger.customer_summary(db, c, lang) for c in rows]

    @app.get("/api/customers/{cid}")
    def customer_detail(cid: int, lang: str = "en", db: Session = Depends(get_db)):
        c = db.get(Customer, cid)
        if not c:
            raise HTTPException(404, "customer not found")
        jobs = db.scalars(select(Job).where(Job.customer_id == cid).order_by(Job.date.desc(), Job.id.desc())).all()
        pays = db.scalars(select(Payment).where(Payment.customer_id == cid)
                          .order_by(Payment.date.desc(), Payment.id.desc())).all()
        return {"summary": ledger.customer_summary(db, c, lang),
                "jobs": [services._job_dict(j) for j in jobs],
                "payments": [services._payment_dict(p) for p in pays]}

    @app.patch("/api/customers/{cid}")
    def customer_patch(cid: int, body: CustomerPatch, db: Session = Depends(get_db)):
        c = db.get(Customer, cid)
        if not c:
            raise HTTPException(404, "customer not found")
        if body.name is not None:
            c.name = body.name.strip()
        if body.phone is not None:
            c.phone = body.phone.strip() or None
        db.commit()
        return services.customer_dict(c)

    @app.post("/api/jobs/{jid}/cancel")
    def job_cancel(jid: int, db: Session = Depends(get_db)):
        j = db.get(Job, jid)
        if not j:
            raise HTTPException(404, "job not found")
        j.status = "cancelled"
        for r in db.scalars(select(Reminder).where(Reminder.job_id == jid)).all():
            r.status = "done"
        db.commit()
        return {"status": "cancelled", "summary": ledger.customer_summary(db, j.customer)}

    @app.get("/api/dues")
    def dues(lang: str = "en", db: Session = Depends(get_db)):
        lang = lang if lang in LANGS else "en"
        rows = ledger.all_dues(db, lang)
        for r in rows:
            c = db.get(Customer, r["customer"]["id"])
            r["whatsapp"] = services.payment_whatsapp(db, c, r, lang)
        return {"total": sum(r["receivable"] for r in rows), "dues": rows}

    @app.get("/api/summary")
    def summary(month: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$"), db: Session = Depends(get_db)):
        today = date.today()
        y, m = (int(month[:4]), int(month[5:])) if month else (today.year, today.month)
        if not 1 <= m <= 12:
            raise HTTPException(422, "month must be YYYY-MM")
        return ledger.month_summary(db, y, m)

    # ------------------------------------------------------------ reminders
    @app.get("/api/reminders")
    def reminders(lang: str = "en", include_future: bool = False, db: Session = Depends(get_db)):
        lang = lang if lang in LANGS else "en"
        today = date.today()
        q = select(Reminder).where(Reminder.status == "pending").order_by(Reminder.due_date)
        out = []
        for r in db.scalars(q).all():
            if r.due_date > today and not include_future:
                continue
            out.append({"id": r.id, "customer": services.customer_dict(r.customer),
                        "service": service_label(r.service_id, lang) if r.service_id else "",
                        "due_date": r.due_date.isoformat(), "overdue": r.due_date <= today,
                        "whatsapp": services.reminder_whatsapp(db, r, lang)})
        return out

    @app.post("/api/reminders/{rid}/status")
    def reminder_status(rid: int, body: StatusIn, db: Session = Depends(get_db)):
        r = db.get(Reminder, rid)
        if not r:
            raise HTTPException(404, "reminder not found")
        if body.status not in ("pending", "sent", "done"):
            raise HTTPException(422, "status must be pending, sent or done")
        r.status = body.status
        db.commit()
        return {"id": r.id, "status": r.status}

    # ------------------------------------------------------------ speech output
    @app.get("/api/tts")
    def tts_endpoint(text: str = Query(..., max_length=400), lang: str = "en"):
        if not (settings.enable_server_tts and tts.available()):
            raise HTTPException(503, "Server text-to-speech is not installed (pip install gTTS)")
        try:
            return Response(tts.synthesize(text, lang if lang in LANGS else "en"), media_type="audio/mpeg")
        except Exception as e:  # network errors etc.
            raise HTTPException(502, f"Text-to-speech failed: {e}")

    # ------------------------------------------------------------ demo data
    @app.post("/api/demo/seed")
    def demo_seed(db: Session = Depends(get_db)):
        from .demo import seed
        return seed(db)

    web_dir = ROOT / "web"
    if web_dir.exists():
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
    return app


app = create_app()
