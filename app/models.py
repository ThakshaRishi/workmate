import json
from datetime import date, datetime, timezone


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    jobs: Mapped[list["Job"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="customer", cascade="all, delete-orphan")


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    service_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    service_text: Mapped[str] = mapped_column(String(160), default="")
    parts_json: Mapped[str] = mapped_column(Text, default="[]")
    amount: Mapped[int] = mapped_column(Integer, default=0)            # rupees
    date: Mapped[date] = mapped_column(Date, default=date.today)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active | cancelled
    recurrence_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    client_tx_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    transcript: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    customer: Mapped[Customer] = relationship(back_populates="jobs")

    @property
    def parts(self):
        return json.loads(self.parts_json or "[]")


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    amount: Mapped[int] = mapped_column(Integer)
    date: Mapped[date] = mapped_column(Date, default=date.today)
    client_tx_id: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    transcript: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    customer: Mapped[Customer] = relationship(back_populates="payments")


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    service_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | sent | done
    customer: Mapped[Customer] = relationship()


class ProcessedTx(Base):
    """Idempotency table: a retried client_tx_id returns the stored response."""
    __tablename__ = "processed_tx"
    __table_args__ = (UniqueConstraint("client_tx_id", "stage"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    client_tx_id: Mapped[str] = mapped_column(String(64), index=True)
    stage: Mapped[str] = mapped_column(String(16))      # transcribe | confirm
    response_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
