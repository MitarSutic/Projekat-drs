"""Upozorenja o nevremenu bez baze, Redis-a i interneta."""
import pytest

from app.services import storm
from app.services.weather_client import WeatherUnavailable, parse_forecast

from .test_weather import RAW, FakeRedis

TRAIL = {"id": 5, "name": "Kopaonik - Pančićev vrh", "lat": 43.27, "lon": 20.8}


def hour(wind=10.0, rain=0.0, code=1):
    return {"time": "t", "wind_speed": wind, "precipitation": rain, "weather_code": code}


def conditions(hours, stale=False):
    return lambda lat, lon: {"forecast": {"hourly": hours}, "stale": stale}


class Recorder:
    def __init__(self):
        self.notified, self.pushed = [], []

    def notify(self, trail_id, message):
        self.notified.append((trail_id, message))
        return [(1, 101), (2, 102)]

    def push(self, user_id, notification_id, trail, message):
        self.pushed.append((user_id, notification_id))


def run(hours, redis=None, stale=False, recorder=None, **kwargs):
    recorder = recorder or Recorder()
    sent = storm.check_storms(
        redis=redis or FakeRedis(),
        thresholds=storm.DEFAULT_THRESHOLDS,
        trails=lambda: [TRAIL],
        conditions=conditions(hours, stale),
        notify=recorder.notify,
        push=recorder.push,
        **kwargs,
    )
    return sent, recorder


# --- pragovi ---

def test_calm_weather_has_no_reasons():
    assert storm.detect_storm([hour(), hour(wind=30, rain=2)]) == []


def test_each_threshold_is_detected():
    assert "vetar" in storm.detect_storm([hour(wind=75)])[0]
    assert "padavine" in storm.detect_storm([hour(rain=12)])[0]
    assert storm.detect_storm([hour(code=95)]) == ["grmljavina"]


def test_values_at_threshold_are_not_storm():
    assert storm.detect_storm([hour(wind=60, rain=10)]) == []


def test_custom_thresholds_are_respected():
    assert storm.detect_storm([hour(wind=45)], {"wind_kmh": 40, "precipitation_mm_h": 10})


# --- ciklus provere ---

def test_storm_creates_notifications_and_pushes_to_followers():
    sent, rec = run([hour(), hour(wind=80)])

    assert sent == 1
    assert rec.notified[0][0] == 5 and "Pančićev vrh" in rec.notified[0][1]
    assert rec.pushed == [(1, 101), (2, 102)]


def test_calm_weather_sends_nothing():
    sent, rec = run([hour(), hour()])
    assert sent == 0 and rec.notified == []


def test_same_alert_is_not_repeated_within_24h():
    redis = FakeRedis()
    run([hour(wind=80)], redis=redis)
    sent, rec = run([hour(wind=80)], redis=redis)

    assert sent == 0 and rec.notified == []
    redis.now = 24 * 3600 + 1
    assert run([hour(wind=80)], redis=redis)[0] == 1


def test_stale_data_does_not_trigger_alerts():
    sent, rec = run([hour(wind=80)], stale=True)
    assert sent == 0 and rec.notified == []


def test_unavailable_forecast_is_skipped():
    def unavailable(lat, lon):
        raise WeatherUnavailable("x")

    rec = Recorder()
    sent = storm.check_storms(
        redis=FakeRedis(), thresholds=storm.DEFAULT_THRESHOLDS, trails=lambda: [TRAIL],
        conditions=unavailable, notify=rec.notify, push=rec.push,
    )
    assert sent == 0 and rec.notified == []


def test_failed_save_allows_retry_in_next_cycle():
    redis = FakeRedis()

    def broken(trail_id, message):
        raise RuntimeError("baza")

    kwargs = dict(
        redis=redis, thresholds=storm.DEFAULT_THRESHOLDS, trails=lambda: [TRAIL],
        conditions=conditions([hour(wind=80)]), push=lambda *a: None,
    )
    assert storm.check_storms(notify=broken, **kwargs) == 0
    assert storm.check_storms(notify=Recorder().notify, **kwargs) == 1


def test_push_failure_does_not_stop_other_followers():
    rec = Recorder()

    def flaky_push(user_id, notification_id, trail, message):
        rec.pushed.append(user_id)
        if user_id == 1:
            raise RuntimeError("redis")

    sent = storm.check_storms(
        redis=FakeRedis(), thresholds=storm.DEFAULT_THRESHOLDS, trails=lambda: [TRAIL],
        conditions=conditions([hour(wind=80)]), notify=rec.notify, push=flaky_push,
    )
    assert sent == 1 and rec.pushed == [1, 2]


# --- satna prognoza krece od tekuceg sata ---

def test_hourly_forecast_starts_at_current_hour():
    raw = {**RAW, "current": {**RAW["current"], "time": "2026-12-02T10:15"}}
    raw["hourly"] = {**RAW["hourly"], "time": [f"2026-12-02T{h:02d}:00" for h in range(24)] * 3}
    hours = parse_forecast(raw)["hourly"]

    assert hours[0]["time"] == "2026-12-02T10:00" and len(hours) == 24
