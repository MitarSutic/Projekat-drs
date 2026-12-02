"""Red poslova u Redis-u. Engine dodaje posao, a worker ga preuzima."""
import json
import uuid

from ..extensions import get_redis

QUEUE_KEY = "queue:jobs"


def enqueue(job_type: str, payload: dict | None = None) -> str:
    """Dodaje posao u red i vraća njegov id. Ne čeka da posao bude urađen."""
    job = {"id": uuid.uuid4().hex, "type": job_type, "payload": payload or {}}
    get_redis().lpush(QUEUE_KEY, json.dumps(job))
    return job["id"]
