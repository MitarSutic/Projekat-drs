"""Provere prognoze bez interneta i bez Redis-a (lažni Redis i lažni API)."""
import pytest

from app.services import circuit_breaker as cb
from app.services import weather, weather_cache
from app.services.weather_client import (
    WeatherError,
    WeatherUnavailable,
    fetch_forecast,
    parse_forecast,
)


class FakeRedis:
    """Podržava samo ono što servis koristi, uz ručni sat za istek ključeva."""

    def __init__(self):
        self.data, self.expires, self.now = {}, {}, 0.0

    def _alive(self, key):
        if key in self.expires and self.expires[key] <= self.now:
            self.data.pop(key, None)
            self.expires.pop(key, None)
        return key in self.data

    def get(self, key):
        return self.data[key] if self._alive(key) else None

    def exists(self, key):
        return int(self._alive(key))

    def set(self, key, value, ex=None, nx=False):
        if nx and self._alive(key):
            return None
        self.data[key] = value
        if ex:
            self.expires[key] = self.now + ex
        else:
            self.expires.pop(key, None)
        return True

    def incr(self, key):
        self._alive(key)
        self.data[key] = int(self.data.get(key, 0)) + 1
        return self.data[key]

    def expire(self, key, seconds):
        self.expires[key] = self.now + seconds

    def delete(self, *keys):
        for key in keys:
            self.data.pop(key, None)
            self.expires.pop(key, None)


RAW = {
    "current": {
        "temperature_2m": 4.5, "wind_speed_10m": 20.0, "precipitation": 0.0,
        "visibility": 24000.0, "weather_code": 3,
    },
    "hourly": {
        "time": [f"2026-12-02T{h % 24:02d}:00" for h in range(72)],
        "wind_speed_10m": [10.0] * 72,
        "precipitation": [0.0] * 72,
        "weather_code": [1] * 72,
    },
    "daily": {
        "time": ["2026-12-02", "2026-12-03", "2026-12-04"],
        "temperature_2m_max": [6, 7, 8], "temperature_2m_min": [-1, 0, 1],
        "precipitation_sum": [0, 1.2, 0], "wind_speed_10m_max": [25, 30, 15],
        "weather_code": [3, 61, 1],
    },
}


class FakeResponse:
    def __init__(self, payload=None, status=200):
        self.payload, self.status = payload, status

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")

    def json(self):
        return self.payload


def make_fetcher(results):
    """results: lista; izuzetak se baca, ostalo se vraća. Broji pozive."""
    calls = []

    def fetcher(lat, lon):
        calls.append((lat, lon))
        result = results[min(len(calls), len(results)) - 1]
        if isinstance(result, Exception):
            raise result
        return result

    fetcher.calls = calls
    return fetcher


FORECAST = parse_forecast(RAW)


# --- A1: klijent ---

def test_parse_forecast_extracts_values():
    assert FORECAST["current"]["temperature"] == 4.5
    assert len(FORECAST["hourly"]) == 24
    assert FORECAST["daily"][1]["precipitation"] == 1.2
    assert len(FORECAST["daily"]) == 3


def test_fetch_forecast_uses_timeout_and_coordinates():
    seen = {}

    def http_get(url, params, timeout):
        seen.update(url=url, params=params, timeout=timeout)
        return FakeResponse(RAW)

    assert fetch_forecast(43.1, 21.9, http_get=http_get)["current"]["wind_speed"] == 20.0
    assert seen["timeout"] == 5
    assert seen["params"]["latitude"] == 43.1 and seen["params"]["forecast_days"] == 3


@pytest.mark.parametrize("bad", [FakeResponse(status=500), FakeResponse({"nema": 1})])
def test_fetch_forecast_wraps_errors(bad):
    with pytest.raises(WeatherError):
        fetch_forecast(1, 2, http_get=lambda *a, **k: bad)


def test_fetch_forecast_wraps_timeout():
    def http_get(*args, **kwargs):
        raise TimeoutError("sporo")

    with pytest.raises(WeatherError):
        fetch_forecast(1, 2, http_get=http_get)


# --- A2: keš ---

def test_cache_keys_round_coordinates():
    assert weather_cache.fresh_key(43.1234, 21.9876) == weather_cache.fresh_key(43.1249, 21.9851)
    assert weather_cache.fresh_key(43.12, 21.98) != weather_cache.fresh_key(43.13, 21.98)


def test_fresh_expires_but_stale_remains():
    redis = FakeRedis()
    weather_cache.store(redis, 43.1, 21.9, FORECAST)
    redis.now = 31 * 60
    assert weather_cache.get_fresh(redis, 43.1, 21.9) is None
    assert weather_cache.get_stale(redis, 43.1, 21.9)["forecast"] == FORECAST
    redis.now = 6 * 3600 + 1
    assert weather_cache.get_stale(redis, 43.1, 21.9) is None


def test_invalidate_removes_both_copies():
    redis = FakeRedis()
    weather_cache.store(redis, 43.1, 21.9, FORECAST)
    weather_cache.invalidate(redis, 43.1, 21.9)
    assert weather_cache.get_stale(redis, 43.1, 21.9) is None


# --- A3: circuit breaker ---

def test_breaker_opens_after_five_failures():
    redis = FakeRedis()
    breaker = cb.CircuitBreaker(redis)
    for _ in range(4):
        breaker.failure()
        assert breaker.allow()
    breaker.failure()
    assert breaker.state() == "open"
    assert not breaker.allow()


def test_breaker_allows_single_probe_after_open_period():
    redis = FakeRedis()
    breaker = cb.CircuitBreaker(redis)
    for _ in range(5):
        breaker.failure()
    redis.now = 61
    assert breaker.state() == "half-open"
    assert breaker.allow() is True   # probni poziv
    assert breaker.allow() is False  # drugi proces ne sme istovremeno


def test_failed_probe_reopens_and_success_closes():
    redis = FakeRedis()
    breaker = cb.CircuitBreaker(redis)
    for _ in range(5):
        breaker.failure()
    redis.now = 61
    assert breaker.allow()
    breaker.failure()
    assert breaker.state() == "open"
    redis.now = 125
    assert breaker.allow()
    breaker.success()
    assert breaker.state() == "closed"


def test_success_resets_failure_count():
    redis = FakeRedis()
    breaker = cb.CircuitBreaker(redis)
    for _ in range(4):
        breaker.failure()
    breaker.success()
    breaker.failure()
    assert breaker.state() == "closed"


# --- A4: servis ---

def test_second_call_is_served_from_cache():
    redis, fetcher = FakeRedis(), make_fetcher([FORECAST])
    first = weather.get_conditions(43.1, 21.9, redis, fetcher)
    second = weather.get_conditions(43.1, 21.9, redis, fetcher)
    assert len(fetcher.calls) == 1
    assert first["stale"] is False and second["forecast"] == FORECAST


def test_api_failure_falls_back_to_stale_copy():
    redis = FakeRedis()
    weather.get_conditions(43.1, 21.9, redis, make_fetcher([FORECAST]))
    redis.now = 40 * 60  # svež istekao, rezervni živ
    result = weather.get_conditions(43.1, 21.9, redis, make_fetcher([WeatherError("x")]))
    assert result["stale"] is True
    assert "aktuelni" in result["note"]


def test_no_data_at_all_raises_unavailable():
    with pytest.raises(WeatherUnavailable):
        weather.get_conditions(43.1, 21.9, FakeRedis(), make_fetcher([WeatherError("x")]))


def test_open_breaker_stops_api_calls():
    redis, fetcher = FakeRedis(), make_fetcher([WeatherError("x")])
    for lat in range(5):  # različite koordinate -> nema keša, svaki poziv ide na API
        with pytest.raises(WeatherUnavailable):
            weather.get_conditions(40 + lat, 20, redis, fetcher)
    assert len(fetcher.calls) == 5
    with pytest.raises(WeatherUnavailable):
        weather.get_conditions(50, 20, redis, fetcher)
    assert len(fetcher.calls) == 5  # breaker otvoren, API nije zvan


def test_recovery_after_open_period():
    redis = FakeRedis()
    failing = make_fetcher([WeatherError("x")])
    for lat in range(5):
        with pytest.raises(WeatherUnavailable):
            weather.get_conditions(40 + lat, 20, redis, failing)
    redis.now = 61
    result = weather.get_conditions(50, 20, redis, make_fetcher([FORECAST]))
    assert result["stale"] is False
    assert cb.CircuitBreaker(redis).state() == "closed"
