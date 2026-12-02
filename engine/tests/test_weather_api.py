"""Ruta GET /api/trails/<id>/weather (baza i spoljni API su zamenjeni)."""
import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import weather as weather_api
from app.errors import ApiError
from app.services.weather_client import WeatherUnavailable

from .test_health import TEST_CONFIG

CONDITIONS = {
    "forecast": {"current": {"temperature": 3.0}, "hourly": [], "daily": []},
    "fetched_at": "2026-12-02T10:00:00+00:00",
    "stale": False,
    "note": None,
}


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def auth(app):
    with app.app_context():
        return {"Authorization": f"Bearer {create_access_token(identity='1')}"}


def test_requires_login(app):
    assert app.test_client().get("/api/trails/1/weather").status_code == 401


def test_returns_conditions_for_summit(app, auth, monkeypatch):
    monkeypatch.setattr(weather_api, "load_summit", lambda trail_id: (43.1, 21.9))
    monkeypatch.setattr(weather_api.weather, "get_conditions", lambda lat, lon: CONDITIONS)

    response = app.test_client().get("/api/trails/7/weather", headers=auth)

    body = response.get_json()
    assert response.status_code == 200
    assert body["trail_id"] == 7 and body["summit"] == {"lat": 43.1, "lon": 21.9}
    assert body["stale"] is False and body["forecast"]["current"]["temperature"] == 3.0


def test_stale_copy_is_marked(app, auth, monkeypatch):
    stale = {**CONDITIONS, "stale": True, "note": "Podaci možda nisu aktuelni."}
    monkeypatch.setattr(weather_api, "load_summit", lambda trail_id: (43.1, 21.9))
    monkeypatch.setattr(weather_api.weather, "get_conditions", lambda lat, lon: stale)

    body = app.test_client().get("/api/trails/7/weather", headers=auth).get_json()

    assert body["stale"] is True and "aktuelni" in body["note"]


def test_unknown_trail_is_404(app, auth, monkeypatch):
    def missing(trail_id):
        raise ApiError(404, "trail_not_found", "Staza ne postoji.")

    monkeypatch.setattr(weather_api, "load_summit", missing)

    response = app.test_client().get("/api/trails/99/weather", headers=auth)

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "trail_not_found"


def test_no_data_is_503(app, auth, monkeypatch):
    def unavailable(lat, lon):
        raise WeatherUnavailable("x")

    monkeypatch.setattr(weather_api, "load_summit", lambda trail_id: (43.1, 21.9))
    monkeypatch.setattr(weather_api.weather, "get_conditions", unavailable)

    response = app.test_client().get("/api/trails/7/weather", headers=auth)

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "weather_unavailable"
