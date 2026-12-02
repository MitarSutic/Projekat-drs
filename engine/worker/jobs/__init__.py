"""Spisak poslova. Novi posao: napisati handle(job_id, payload) i dodati ga ovde."""
from . import ping

HANDLERS = {
    "ping": ping.handle,
}
