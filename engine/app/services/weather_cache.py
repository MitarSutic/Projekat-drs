"""Keš prognoze: svež 30 min, rezervna kopija 6 h (za slučaj da API ne radi)."""
import json
from datetime import datetime, timezone

FRESH_SECONDS = 30 * 60
STALE_SECONDS = 6 * 3600


def _coords(lat: float, lon: float) -> str:
    # 2 decimale (~1 km): bliske staze dele isti unos
    return f"{lat:.2f}:{lon:.2f}"


def fresh_key(lat, lon) -> str:
    return f"weather:fresh:{_coords(lat, lon)}"


def stale_key(lat, lon) -> str:
    return f"weather:stale:{_coords(lat, lon)}"


def _load(redis, key):
    raw = redis.get(key)
    return json.loads(raw) if raw else None


def get_fresh(redis, lat, lon):
    return _load(redis, fresh_key(lat, lon))


def get_stale(redis, lat, lon):
    return _load(redis, stale_key(lat, lon))


def store(redis, lat, lon, forecast: dict) -> dict:
    entry = {"forecast": forecast, "fetched_at": datetime.now(timezone.utc).isoformat()}
    raw = json.dumps(entry)
    redis.set(fresh_key(lat, lon), raw, ex=FRESH_SECONDS)
    redis.set(stale_key(lat, lon), raw, ex=STALE_SECONDS)
    return entry


def invalidate(redis, lat, lon) -> None:
    """Poziva se kada se promene koordinate vrha staze."""
    redis.delete(fresh_key(lat, lon), stale_key(lat, lon))
