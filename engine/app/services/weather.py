"""Uslovi na vrhu: keš -> circuit breaker -> Open-Meteo -> rezervna kopija."""
import logging

from . import weather_cache
from .circuit_breaker import CircuitBreaker
from .weather_client import WeatherError, WeatherUnavailable, fetch_forecast

log = logging.getLogger(__name__)

STALE_NOTE = "Podaci možda nisu aktuelni."


def get_conditions(lat: float, lon: float, redis=None, fetcher=fetch_forecast) -> dict:
    """Vraća {"forecast", "fetched_at", "stale", "note"}.

    stale=True znači da je prikazana rezervna kopija jer API trenutno ne radi.
    Baca WeatherUnavailable samo ako nema nikakvih podataka.
    """
    if redis is None:
        from ..extensions import get_redis

        redis = get_redis()

    cached = weather_cache.get_fresh(redis, lat, lon)
    if cached:
        return _result(cached, stale=False)

    breaker = CircuitBreaker(redis)
    if breaker.allow():
        try:
            forecast = fetcher(lat, lon)
        except WeatherError as error:
            log.warning("Prognoza nije dobijena: %s", error)
            breaker.failure()
        else:
            breaker.success()
            return _result(weather_cache.store(redis, lat, lon, forecast), stale=False)

    stale = weather_cache.get_stale(redis, lat, lon)
    if stale:
        return _result(stale, stale=True)
    raise WeatherUnavailable("Prognoza trenutno nije dostupna.")


def _result(entry: dict, stale: bool) -> dict:
    return {
        "forecast": entry["forecast"],
        "fetched_at": entry["fetched_at"],
        "stale": stale,
        "note": STALE_NOTE if stale else None,
    }
