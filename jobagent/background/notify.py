"""Tell the user something: always in the app inbox, and by email or Telegram when the server has them set up
and the user asked for it."""
from __future__ import annotations

import logging
import os
import re

import httpx
from django.core.mail import EmailMessage, get_connection

from ..models import Notification, User

log = logging.getLogger("jobagent.notify")
SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
TIMEOUT = 15


class _HideTelegram(logging.Filter):
    """httpx logs every address it calls, and Telegram puts the bot token in the address."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "api.telegram.org" not in record.getMessage()


logging.getLogger("httpx").addFilter(_HideTelegram())


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


def email_available() -> bool:
    return bool(_env("EMAIL_HOST"))


def telegram_available() -> bool:
    return bool(_env("TELEGRAM_BOT_TOKEN"))


def add(uid: int, kind: str, title: str, body: str = "", page: str = "") -> Notification:
    return Notification.objects.create(user_id=uid, kind=kind, title=title[:300], body=body[:5000], page=page)


def send_email(to: str, title: str, body: str) -> bool:
    if not email_available():
        return False
    try:
        port = int(_env("EMAIL_PORT", "587"))
        tls = _env("EMAIL_USE_TLS", "1").lower() in ("1", "true", "yes", "on")
        user = _env("EMAIL_HOST_USER")
        connection = get_connection(SMTP_BACKEND, host=_env("EMAIL_HOST"), port=port, username=user,
                                    password=_env("EMAIL_HOST_PASSWORD"), use_tls=tls and port != 465,
                                    use_ssl=port == 465, timeout=TIMEOUT)
        sender = _env("DEFAULT_FROM_EMAIL") or _env("DEFAULT_FROM") or user or "jobpilot@localhost"
        # One line only: job titles come from outside and must not add mail headers.
        subject = re.sub(r"\s+", " ", title).strip()[:200]
        EmailMessage(subject, f"{title}\n\n{body}\n\nTurn these messages off in JobPilot under Automation.",
                     sender, [to], connection=connection).send()
        return True
    except Exception as e:  # noqa: BLE001 - a broken mail server must not stop the automation
        log.warning("email was not sent: %s", type(e).__name__)
        return False


def send_telegram(chat_id: str, title: str, body: str) -> bool:
    if not telegram_available() or not re.fullmatch(r"-?[0-9]{1,20}", chat_id or ""):
        return False
    try:
        r = httpx.post(f"https://api.telegram.org/bot{_env('TELEGRAM_BOT_TOKEN')}/sendMessage", timeout=TIMEOUT,
                       json={"chat_id": chat_id, "text": f"{title}\n\n{body}"[:4000]})
        if r.status_code != 200:
            log.warning("Telegram refused a message: HTTP %s", r.status_code)
        return r.status_code == 200
    except Exception as e:  # noqa: BLE001 - and never log the text: it holds the token
        log.warning("Telegram message was not sent: %s", type(e).__name__)
        return False


def deliver(uid: int, title: str, body: str, *, email: bool, telegram_chat_id: str) -> list[str]:
    """Send outside the app, on the channels the user turned on. Blocks, so never call it in a request handler."""
    sent = []
    if email and email_available():
        to = User.objects.filter(pk=uid).values_list("email", flat=True).first()
        if to and send_email(to, title, body):
            sent.append("email")
    if telegram_chat_id and send_telegram(telegram_chat_id, title, body):
        sent.append("telegram")
    return sent
