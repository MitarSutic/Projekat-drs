import pytest

from app import create_app
from app.api import health

TEST_CONFIG = {
    "TESTING": True,
    "SECRET_KEY": "test-secret-key-" * 3,
    "JWT_SECRET_KEY": "test-jwt-secret-" * 3,
    "CLIENT_URL": "http://localhost:5173",
    "SOCKETIO_MESSAGE_QUEUE": None,
}


@pytest.fixture
def client():
    return create_app(TEST_CONFIG).test_client()


def test_health_ok(client, monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda: True)
    monkeypatch.setattr(health, "check_redis", lambda: True)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_health_reports_unavailable_service(client, monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda: True)
    monkeypatch.setattr(health, "check_redis", lambda: False)

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.get_json()["services"] == {"database": "ok", "redis": "unavailable"}


def test_unknown_route_uses_common_error_format(client):
    response = client.get("/api/ne-postoji")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"
