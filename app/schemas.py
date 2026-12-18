from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field


class ParseIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str = "en"
    client_tx_id: Optional[str] = Field(default=None, max_length=64)


class ConfirmIn(BaseModel):
    client_tx_id: str = Field(min_length=6, max_length=64)
    intent: str                                  # CREATE_JOB | LOG_PAYMENT
    customer: Optional[str] = None
    phone: Optional[str] = None
    service_id: Optional[str] = None
    service_text: Optional[str] = None
    parts: List[str] = []
    amount: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    payment_amount: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    recurrence_days: Optional[int] = Field(default=None, ge=1, le=3650)
    language: str = "en"
    transcript: str = ""
    date: Optional[date] = None


class CustomerPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)


class StatusIn(BaseModel):
    status: str                                  # pending | sent | done
