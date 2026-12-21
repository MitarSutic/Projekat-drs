"""Spisak poslova. Novi posao: napisati handle(job_id, payload) i dodati ga ovde."""
from . import generate_report, ping, send_email

HANDLERS = {
    "ping": ping.handle,
    "send_email": send_email.handle,
    "generate_report": generate_report.handle,
}
