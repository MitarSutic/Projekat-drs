from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from ..extensions import db, get_redis

bp = Blueprint("health", __name__)


def check_database() -> bool:
    try:
        db.session.execute(text("SELECT 1"))
        return True
    except Exception:
        current_app.logger.exception("Baza nije dostupna")
        return False


def check_redis() -> bool:
    try:
        return bool(get_redis().ping())
    except Exception:
        current_app.logger.exception("Redis nije dostupan")
        return False


@bp.get("/health")
def health():
    results = {"database": check_database(), "redis": check_redis()}
    healthy = all(results.values())
    body = {
        "status": "ok" if healthy else "error",
        "services": {name: "ok" if ok else "unavailable" for name, ok in results.items()},
    }
    return jsonify(body), 200 if healthy else 503
