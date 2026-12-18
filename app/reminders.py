"""Reminder text and WhatsApp deep links. Nothing is ever sent automatically: the link only
opens WhatsApp with the message pre-filled; the worker reviews it and presses send."""
import re
from urllib.parse import quote

from .config import get_settings
from .nlp.lexicon import get_lexicon


def normalize_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 10:
        digits = get_settings().default_country_code + digits
    return digits if len(digits) >= 11 else None


def whatsapp_link(phone: str | None, text: str) -> str:
    p = normalize_phone(phone)
    base = f"https://wa.me/{p}" if p else "https://wa.me/"
    return f"{base}?text={quote(text)}"


def payment_reminder_text(lang: str, name: str, amount: int, service: str) -> str:
    return get_lexicon(lang).templates["payment_reminder"].format(
        name=name, amount=f"{amount:,}", service=service or "")


def service_reminder_text(lang: str, name: str, service: str) -> str:
    return get_lexicon(lang).templates["service_reminder"].format(name=name, service=service or "")
