"""Probni posao koji pokazuje da red i procesi rade."""
import json
import logging
import os
import time

from app.extensions import get_redis

log = logging.getLogger("worker.jobs.ping")


def result_key(job_id: str) -> str:
    return f"job:result:{job_id}"


def handle(job_id: str, payload: dict) -> None:
    time.sleep(1)  # glumi spor posao
    result = {"pid": os.getpid(), "message": payload.get("message", "")}
    get_redis().set(result_key(job_id), json.dumps(result), ex=60)
    log.info("Posao završen")
