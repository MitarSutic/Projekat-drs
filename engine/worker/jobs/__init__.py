"""Spisak poslova. Novi posao: napisati handle(job_id, payload) i dodati ga ovde."""
from . import ping, send_email

HANDLERS = {
    "ping": ping.handle,
    "send_email": send_email.handle,
}
