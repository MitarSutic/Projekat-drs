"""Izvršava jedan posao unutar zasebnog procesa."""
import logging
import signal

from app import create_app

from .jobs import HANDLERS


def setup_logging() -> None:
    # svaki novi proces mora sam da podesi ispis
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(processName)s] %(message)s",
    )


def execute(job: dict) -> None:
    """Poziva funkciju za tip posla. Mora se pozvati unutar app konteksta."""
    handler = HANDLERS.get(job["type"])
    if handler is None:
        raise ValueError(f"Nepoznat tip posla: {job['type']}")
    handler(job["id"], job.get("payload", {}))


def run_job(job: dict) -> None:
    # Ctrl+C obrađuje glavni proces; započet posao se dovršava
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    setup_logging()
    app = create_app()  # proces ima svoje veze ka bazi i Redis-u
    with app.app_context():
        execute(job)
