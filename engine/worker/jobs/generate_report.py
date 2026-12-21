"""Posao "generate_report": pravi PDF izveštaj. Payload: {"reportId"}.

Iz Engine-a: enqueue("generate_report", {"reportId": ...})
"""
from app.services.reports import generate


def handle(job_id: str, payload: dict) -> None:
    generate(payload["reportId"])
