"""Business logic between the HTTP layer, the NLP pipeline and the ledger."""
import difflib
import json
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import ledger
from .models import Customer, Job, Payment, ProcessedTx, Reminder
from .nlp.lexicon import LANGS, get_lexicon, recurrence_for, service_label
from .reminders import payment_reminder_text, service_reminder_text, whatsapp_link


def money(n: int) -> str:
    return f"{n:,}"


# ---------------- idempotency ----------------
def stored(db: Session, tx_id: str | None, stage: str):
    if not tx_id:
        return None
    row = db.scalar(select(ProcessedTx).where(ProcessedTx.client_tx_id == tx_id, ProcessedTx.stage == stage))
    return json.loads(row.response_json) if row else None


def store(db: Session, tx_id: str | None, stage: str, response: dict):
    if not tx_id:
        return
    db.add(ProcessedTx(client_tx_id=tx_id, stage=stage, response_json=json.dumps(response, ensure_ascii=False)))
    db.commit()


# ---------------- customers ----------------
def find_customer(db: Session, name: str | None):
    if not name:
        return None
    key = name.strip().casefold()
    customers = db.scalars(select(Customer)).all()
    by_key = {c.name.casefold(): c for c in customers}
    if key in by_key:
        return by_key[key]
    close = difflib.get_close_matches(key, list(by_key), n=1, cutoff=0.84)
    return by_key[close[0]] if close else None


def get_or_create_customer(db: Session, name: str, phone: str | None, lang: str) -> Customer:
    c = find_customer(db, name)
    if c is None:
        c = Customer(name=name.strip(), phone=(phone or None), language=lang if lang in LANGS else "en")
        db.add(c)
        db.flush()
    elif phone and not c.phone:
        c.phone = phone
    return c


def customer_dict(c: Customer):
    return {"id": c.id, "name": c.name, "phone": c.phone, "language": c.language}


# ---------------- drafts and queries ----------------
def answer_query(db: Session, draft: dict, lang: str) -> dict:
    lex = get_lexicon(lang)
    tpl = lex.templates
    kind = (draft.get("query") or {}).get("kind", "ASK_CUSTOMER")
    if kind == "MONTH":
        today = date.today()
        m = ledger.month_summary(db, today.year, today.month)
        return {"kind": kind, "text": tpl["month_summary"].format(
            charges=money(m["charges"]), collected=money(m["collected"])), "data": m}
    if kind == "DUES_LIST":
        dues = ledger.all_dues(db, lang)
        if not dues:
            return {"kind": kind, "text": tpl["dues_none"], "data": {"dues": []}}
        total = sum(r["receivable"] for r in dues)
        return {"kind": kind, "text": tpl["dues_total"].format(count=len(dues), amount=money(total)),
                "data": {"dues": dues, "total": total}}
    name = draft["slots"].get("customer")
    if kind == "ASK_CUSTOMER" or not name:
        return {"kind": "ASK_CUSTOMER", "text": tpl["ask_customer"], "data": None}
    c = find_customer(db, name)
    if c is None:
        return {"kind": "UNKNOWN_CUSTOMER", "text": tpl["unknown_customer"].format(name=name), "data": None}
    summ = ledger.customer_summary(db, c, lang)
    if summ["balance"] > 0:
        text = tpl["balance_owes"].format(name=c.name, amount=money(summ["balance"]))
    elif summ["balance"] < 0:
        text = tpl["balance_advance"].format(name=c.name, amount=money(-summ["balance"]))
    else:
        text = tpl["balance_clear"].format(name=c.name)
    return {"kind": "BALANCE", "text": text, "data": summ}


def enrich_draft(db: Session, draft: dict, client_tx_id: str | None = None) -> dict:
    lang = draft["language"]
    draft["client_tx_id"] = client_tx_id
    cust = draft["slots"].get("customer")
    match = find_customer(db, cust) if cust else None
    draft["customer_matched"] = bool(match)
    if match:
        draft["slots"]["customer"] = match.name           # canonical spelling from the ledger
        draft["slots"]["phone"] = match.phone
    if draft["intent"] == "QUERY":
        draft["answer"] = answer_query(db, draft, lang)
    return draft


# ---------------- confirm (Job Card -> ledger) ----------------
def _job_dict(j: Job):
    return {"id": j.id, "customer_id": j.customer_id, "service_id": j.service_id, "service": j.service_text,
            "parts": j.parts, "amount": j.amount, "date": j.date.isoformat(), "status": j.status,
            "recurrence_days": j.recurrence_days}


def _payment_dict(p: Payment):
    return {"id": p.id, "customer_id": p.customer_id, "job_id": p.job_id, "amount": p.amount,
            "date": p.date.isoformat()}


def confirm(db: Session, p) -> dict:
    prior = stored(db, p.client_tx_id, "confirm")
    if prior:
        prior["duplicate"] = True
        return prior
    lang = p.language if p.language in LANGS else "en"
    tpl = get_lexicon(lang).templates
    if p.intent not in ("CREATE_JOB", "LOG_PAYMENT"):
        raise HTTPException(422, "intent must be CREATE_JOB or LOG_PAYMENT")
    if not p.customer or not p.customer.strip():
        raise HTTPException(422, "customer is required")
    if p.intent == "CREATE_JOB":
        if not (p.service_id or (p.service_text and p.service_text.strip())):
            raise HTTPException(422, "service is required")
        if p.amount is None:
            raise HTTPException(422, "amount is required (enter 0 for a no-charge visit)")
    if p.intent == "LOG_PAYMENT" and not p.payment_amount:
        raise HTTPException(422, "payment_amount must be greater than 0")

    try:
        cust = get_or_create_customer(db, p.customer, p.phone, lang)
        job = pay = None
        if p.intent == "CREATE_JOB":
            label = (p.service_text or "").strip() or service_label(p.service_id, lang)
            days = p.recurrence_days or (recurrence_for(p.service_id) if p.service_id else None)
            job = Job(customer_id=cust.id, service_id=p.service_id, service_text=label,
                      parts_json=json.dumps(p.parts, ensure_ascii=False), amount=p.amount,
                      date=p.date or date.today(), recurrence_days=days, language=lang,
                      client_tx_id=p.client_tx_id, transcript=p.transcript)
            db.add(job)
            db.flush()
            if days:
                db.add(Reminder(customer_id=cust.id, job_id=job.id, service_id=p.service_id,
                                due_date=job.date + timedelta(days=days)))
            if p.payment_amount:
                pay = Payment(customer_id=cust.id, job_id=job.id, amount=p.payment_amount,
                              date=job.date, client_tx_id=f"{p.client_tx_id}:pay", transcript=p.transcript)
                db.add(pay)
            reply = tpl["saved_job"].format(name=cust.name, service=label, amount=money(p.amount))
        else:
            pay = Payment(customer_id=cust.id, amount=p.payment_amount, date=p.date or date.today(),
                          client_tx_id=p.client_tx_id, transcript=p.transcript)
            db.add(pay)
            reply = tpl["saved_payment"].format(name=cust.name, amount=money(p.payment_amount))
        db.commit()
    except IntegrityError:
        db.rollback()
        prior = stored(db, p.client_tx_id, "confirm")
        if prior:
            prior["duplicate"] = True
            return prior
        raise HTTPException(409, "This transaction id was already used for a different record")

    resp = {"status": "saved", "duplicate": False, "job": _job_dict(job) if job else None,
            "payment": _payment_dict(pay) if pay else None,
            "summary": ledger.customer_summary(db, cust, lang), "reply": reply}
    store(db, p.client_tx_id, "confirm", resp)
    return resp


# ---------------- WhatsApp drafts ----------------
def latest_service_text(db: Session, customer_id: int) -> str:
    j = db.scalar(select(Job).where(Job.customer_id == customer_id, Job.status == "active")
                  .order_by(Job.date.desc(), Job.id.desc()))
    return j.service_text if j else ""


def payment_whatsapp(db: Session, c: Customer, summary: dict, lang: str) -> dict:
    text = payment_reminder_text(lang, c.name, summary["receivable"], latest_service_text(db, c.id))
    return {"text": text, "link": whatsapp_link(c.phone, text), "phone_missing": not c.phone}


def reminder_whatsapp(db: Session, r: Reminder, lang: str) -> dict:
    label = service_label(r.service_id, lang) if r.service_id else ""
    text = service_reminder_text(lang, r.customer.name, label)
    return {"text": text, "link": whatsapp_link(r.customer.phone, text), "phone_missing": not r.customer.phone}
