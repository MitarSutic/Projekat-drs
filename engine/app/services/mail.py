"""Slanje imejla preko SMTP-a (u razvoju Mailtrap). Poziva se iz worker-a, ne iz rute.

Ako MAIL_SERVER nije podešen u .env, imejl se samo ispisuje u log worker-a,
pa sve radi i bez Mailtrap naloga.
"""
import logging
import smtplib
from email.message import EmailMessage

from flask import current_app

log = logging.getLogger(__name__)


def build_message(to: str, subject: str, body: str, sender: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = sender
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    return message


def send_mail(to: str, subject: str, body: str) -> None:
    config = current_app.config
    message = build_message(to, subject, body, config.get("MAIL_FROM", "noreply@drs26.local"))

    server = config.get("MAIL_SERVER")
    if not server:
        log.info("MAIL_SERVER nije podešen; imejl nije poslat:\n%s", message)
        return

    with smtplib.SMTP(server, config.get("MAIL_PORT", 587), timeout=10) as smtp:
        if config.get("MAIL_USE_TLS", True):
            smtp.starttls()
        if config.get("MAIL_USERNAME"):
            smtp.login(config["MAIL_USERNAME"], config.get("MAIL_PASSWORD", ""))
        smtp.send_message(message)
    log.info("Imejl poslat na %s: %s", to, subject)
