"""Sva podešavanja dolaze iz promenljivih okruženja (fajl .env u korenu projekta)."""
import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

REQUIRED = ("SECRET_KEY", "JWT_SECRET_KEY")


def _database_url() -> str:
    if url := os.getenv("DATABASE_URL"):
        return url
    user = quote(os.getenv("POSTGRES_USER", "drs"), safe="")
    password = quote(os.getenv("POSTGRES_PASSWORD", ""), safe="")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5432")
    name = os.getenv("POSTGRES_DB", "drs26")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"


def _redis_url() -> str:
    if url := os.getenv("REDIS_URL"):
        return url
    password = quote(os.getenv("REDIS_PASSWORD", ""), safe="")
    host = os.getenv("REDIS_HOST", "127.0.0.1")
    port = os.getenv("REDIS_PORT", "6379")
    return f"redis://:{password}@{host}:{port}/0"


class Config:
    def __init__(self) -> None:
        self.DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
        self.SECRET_KEY = os.getenv("SECRET_KEY", "")
        self.JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
        # koliko sati važi token posle prijave (podrazumevano bi bilo samo 15 min)
        self.JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(os.getenv("JWT_ACCESS_TOKEN_HOURS", "8")))

        self.ENGINE_HOST = os.getenv("ENGINE_HOST", "127.0.0.1")
        self.ENGINE_PORT = int(os.getenv("ENGINE_PORT", "5000"))
        self.CLIENT_URL = os.getenv("CLIENT_URL", "http://localhost:5173")

        self.SQLALCHEMY_DATABASE_URI = _database_url()
        self.SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "connect_args": {"connect_timeout": 3},
        }

        self.REDIS_URL = _redis_url()
        self.SOCKETIO_MESSAGE_QUEUE = self.REDIS_URL
        self.SOCKETIO_ASYNC_MODE = os.getenv("SOCKETIO_ASYNC_MODE", "threading")

        self.WORKER_MAX_JOBS = int(os.getenv("WORKER_MAX_JOBS", "4"))
        self.STORM_THRESHOLDS = {
            "wind_kmh": float(os.getenv("STORM_WIND_KMH", "60")),
            "precipitation_mm_h": float(os.getenv("STORM_PRECIPITATION_MM_H", "10")),
        }
        self.SCHEDULER_INTERVAL_SECONDS = int(os.getenv("SCHEDULER_INTERVAL_SECONDS", "1800"))

        # Imejl (SMTP, u razvoju Mailtrap). Bez MAIL_SERVER imejl se samo ispisuje u log worker-a.
        self.MAIL_SERVER = os.getenv("MAIL_SERVER", "")
        self.MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
        self.MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
        self.MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
        self.MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "1") == "1"
        self.MAIL_FROM = os.getenv("MAIL_FROM", "Planinarske staze <noreply@drs26.local>")


def check_required(config) -> None:
    missing = [key for key in REQUIRED if not config.get(key)]
    if missing:
        raise RuntimeError(
            f"U fajlu .env nedostaje: {', '.join(missing)} (pogledajte .env.example)"
        )
