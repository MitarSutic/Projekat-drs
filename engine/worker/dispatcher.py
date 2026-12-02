"""Čeka poslove iz reda i za svaki pokreće zaseban proces."""
import json
import logging
import multiprocessing as mp
import time

import redis

from app import create_app
from app.extensions import get_redis
from app.services.queue import QUEUE_KEY

from . import scheduler
from .runner import run_job, setup_logging

log = logging.getLogger("worker.dispatcher")


def remove_finished(processes: list) -> list:
    running = []
    for process in processes:
        if process.is_alive():
            running.append(process)
            continue
        process.join()
        if process.exitcode != 0:
            log.error("Posao %s nije uspeo (kod %s)", process.name, process.exitcode)
    return running


def start_scheduler(stop) -> mp.Process:
    process = mp.Process(target=scheduler.run, args=(stop,), name="scheduler")
    process.start()
    return process


def main() -> None:
    setup_logging()
    app = create_app()
    max_jobs = app.config["WORKER_MAX_JOBS"]

    stop = mp.Event()
    scheduler_process = start_scheduler(stop)
    jobs: list = []
    log.info("Worker je pokrenut (najviše %s poslova istovremeno). Prekid: Ctrl+C", max_jobs)

    try:
        with app.app_context():
            while True:
                jobs = remove_finished(jobs)
                if not scheduler_process.is_alive():
                    log.error("Scheduler se ugasio, pokrećem ga ponovo")
                    time.sleep(5)
                    scheduler_process = start_scheduler(stop)
                if len(jobs) >= max_jobs:
                    time.sleep(0.2)
                    continue
                try:
                    # kratak timeout, da Ctrl+C radi i na Windows-u
                    item = get_redis().brpop(QUEUE_KEY, timeout=1)
                except redis.RedisError as error:
                    log.error("Redis nije dostupan: %s", error)
                    time.sleep(3)
                    continue
                if item is None:
                    continue
                try:
                    job = json.loads(item[1])
                    name = f"{job['type']}-{job['id'][:8]}"
                except (ValueError, KeyError, TypeError):
                    log.error("Neispravan posao u redu: %r", item[1])
                    continue
                process = mp.Process(target=run_job, args=(job,), name=name)
                process.start()
                jobs.append(process)
                log.info("Pokrenut posao %s u procesu %s", name, process.pid)
    except KeyboardInterrupt:
        log.info("Zaustavljanje...")
    finally:
        stop.set()
        for process in [*jobs, scheduler_process]:
            process.join(timeout=10)
            if process.is_alive():
                process.terminate()
