"""Deterministic balance engine (paper Eq. 4-8).

C_c = sum of active job charges, P_c = sum of payments, B_c = C_c - P_c.
Status: NO_ACTIVITY | ADVANCE (B<0) | SETTLED (B=0) | PARTIAL (0<B<C and P>0) | PENDING (P=0, C>0).
Receivable R_c = max(0, B_c). An advance (B<0) automatically absorbs future jobs because
the balance is always recomputed from the full history.
"""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Customer, Job, Payment


def account_status(charges: int, payments: int) -> dict:
    balance = charges - payments
    if charges == 0 and payments == 0:
        status = "NO_ACTIVITY"
    elif balance < 0:
        status = "ADVANCE"
    elif balance == 0:
        status = "SETTLED"
    elif payments > 0:
        status = "PARTIAL"
    else:
        status = "PENDING"
    return {"charges": charges, "payments": payments, "balance": balance,
            "receivable": max(0, balance), "status": status}


def customer_totals(db: Session, customer_id: int) -> dict:
    charges = db.scalar(select(func.coalesce(func.sum(Job.amount), 0))
                        .where(Job.customer_id == customer_id, Job.status == "active")) or 0
    paid = db.scalar(select(func.coalesce(func.sum(Payment.amount), 0))
                     .where(Payment.customer_id == customer_id)) or 0
    return account_status(int(charges), int(paid))


def customer_summary(db: Session, customer: Customer, lang: str = "en") -> dict:
    from .nlp.lexicon import get_lexicon
    t = customer_totals(db, customer.id)
    t["status_label"] = get_lexicon(lang).status_labels[t["status"]]
    t["customer"] = {"id": customer.id, "name": customer.name, "phone": customer.phone}
    return t


def all_dues(db: Session, lang: str = "en") -> list:
    rows = [customer_summary(db, c, lang) for c in db.scalars(select(Customer)).all()]
    rows = [r for r in rows if r["receivable"] > 0]
    return sorted(rows, key=lambda r: r["receivable"], reverse=True)


def month_summary(db: Session, year: int, month: int) -> dict:
    start = date(year, month, 1)
    end = date(year + (month == 12), (month % 12) + 1, 1)
    charges = db.scalar(select(func.coalesce(func.sum(Job.amount), 0)).where(
        Job.status == "active", Job.date >= start, Job.date < end)) or 0
    jobs = db.scalar(select(func.count(Job.id)).where(
        Job.status == "active", Job.date >= start, Job.date < end)) or 0
    collected = db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(
        Payment.date >= start, Payment.date < end)) or 0
    pays = db.scalar(select(func.count(Payment.id)).where(
        Payment.date >= start, Payment.date < end)) or 0
    outstanding = sum(r["receivable"] for r in all_dues(db))
    return {"month": f"{year:04d}-{month:02d}", "charges": int(charges), "collected": int(collected),
            "jobs": int(jobs), "payments": int(pays), "outstanding_total": int(outstanding)}
