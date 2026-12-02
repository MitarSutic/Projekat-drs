"""Posao "send_email": šalje jedan imejl. Payload: {"to", "subject", "body"}.

Iz Engine-a: enqueue("send_email", {"to": ..., "subject": ..., "body": ...})
"""
from app.services.mail import send_mail


def handle(job_id: str, payload: dict) -> None:
    send_mail(payload["to"], payload["subject"], payload["body"])
