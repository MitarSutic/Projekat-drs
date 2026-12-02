"""Trajni proces za periodične poslove (provera nevremena)."""
import logging
import signal

from app import create_app
from app.services.storm import check_storms

from .runner import setup_logging

log = logging.getLogger("worker.scheduler")


def run_cycle() -> None:
    sent = check_storms()
    log.info("Ciklus provere završen, poslato upozorenja: %s", sent)


def run(stop) -> None:
    """Ponavlja run_cycle dok glavni proces ne postavi događaj stop."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    setup_logging()
    app = create_app()
    interval = app.config["SCHEDULER_INTERVAL_SECONDS"]

    while not stop.is_set():
        try:
            with app.app_context():
                run_cycle()
        except Exception:
            log.exception("Ciklus nije uspeo; sledeći pokušaj za %s s", interval)
        stop.wait(interval)
