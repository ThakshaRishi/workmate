"""Demo data so the dashboards are not empty on first run."""
import json
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Customer, Job, Payment, Reminder


def seed(db: Session) -> dict:
    if db.scalar(select(Customer).limit(1)):
        return {"seeded": False, "reason": "database already has data"}
    today = date.today()

    def customer(name, phone, lang):
        c = Customer(name=name, phone=phone, language=lang)
        db.add(c)
        db.flush()
        return c

    def job(c, service_id, text, amount, days_ago, parts=(), recur=None):
        j = Job(customer_id=c.id, service_id=service_id, service_text=text, amount=amount,
                parts_json=json.dumps(list(parts)), date=today - timedelta(days=days_ago),
                recurrence_days=recur, language=c.language)
        db.add(j)
        db.flush()
        if recur:
            db.add(Reminder(customer_id=c.id, job_id=j.id, service_id=service_id,
                            due_date=j.date + timedelta(days=recur)))
        return j

    def pay(c, amount, days_ago):
        db.add(Payment(customer_id=c.id, amount=amount, date=today - timedelta(days=days_ago)))

    ramesh = customer("Ramesh", "9876543210", "ta")
    job(ramesh, "ac_service", "AC service", 1200, 190, recur=180)      # reminder already due
    pay(ramesh, 600, 190)
    job(ramesh, "wiring", "Wiring", 800, 10)
    suresh = customer("Suresh", "9876500001", "te")
    job(suresh, "water_filter", "Water filter service", 700, 100, recur=90)
    pay(suresh, 700, 100)
    anitha = customer("Anitha", "9876500002", "kn")
    job(anitha, "pipe_leak", "Pipe leak repair", 450, 5, parts=["Pipe"])
    pay(anitha, 600, 3)                                                  # advance of 150
    joseph = customer("Joseph", None, "ml")
    job(joseph, "fan_repair", "Fan repair", 350, 2, parts=["Capacitor"])
    db.commit()
    return {"seeded": True, "customers": 4}
