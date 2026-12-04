"""Admin: lista korisnika, brisanje i statistika (baza je zamenjena)."""
import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import admin as admin_api
from app.models import Role
from app.services import auth as auth_service

from .test_auth import FakeUsers, make_user
from .test_health import TEST_CONFIG


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def users(monkeypatch):
    fake = FakeUsers()
    fake.deleted = []
    monkeypatch.setattr(auth_service, "load_user", fake.by_id.get)
    monkeypatch.setattr(admin_api, "list_users", lambda: list(fake.by_id.values()))
    monkeypatch.setattr(admin_api, "delete_user", lambda user: fake.deleted.append(fake.by_id.pop(user.id)))
    fake.add(make_user(user_id=1, role=Role.ADMIN, email="admin@example.com"))
    fake.add(make_user(user_id=2, role=Role.HIKER, email="pera@example.com"))
    return fake


@pytest.fixture
def client(app, users):
    return app.test_client()


def auth(app, user_id):
    with app.app_context():
        return {"Authorization": f"Bearer {create_access_token(identity=str(user_id))}"}


def test_admin_routes_require_admin(app, client):
    for method, url in [("get", "/api/admin/users"), ("get", "/api/admin/stats"),
                        ("get", "/api/admin/role-requests"), ("delete", "/api/admin/users/1")]:
        assert getattr(client, method)(url, headers=auth(app, 2)).status_code == 403


def test_list_users(app, client):
    body = client.get("/api/admin/users", headers=auth(app, 1)).get_json()

    assert [u["email"] for u in body["users"]] == ["admin@example.com", "pera@example.com"]
    assert all("passwordHash" not in u for u in body["users"])


def test_delete_user(app, client, users):
    response = client.delete("/api/admin/users/2", headers=auth(app, 1))

    assert response.status_code == 204
    assert [u.id for u in users.deleted] == [2]


def test_deleted_user_token_stops_working(app, client):
    token = auth(app, 2)
    client.delete("/api/admin/users/2", headers=auth(app, 1))

    assert client.get("/api/users/me", headers=token).status_code == 401


def test_admin_cannot_delete_self(app, client, users):
    response = client.delete("/api/admin/users/1", headers=auth(app, 1))

    assert response.status_code == 409
    assert users.deleted == []


def test_delete_unknown_user_is_404(app, client):
    assert client.delete("/api/admin/users/99", headers=auth(app, 1)).status_code == 404


def test_stats(app, client, monkeypatch):
    stats = {"users": {"total": 2, "hikers": 1, "authors": 0, "admins": 1},
             "pendingRoleRequests": 1, "trails": 0, "hikes": 0}
    monkeypatch.setattr(admin_api, "load_stats", lambda: stats)

    assert client.get("/api/admin/stats", headers=auth(app, 1)).get_json() == stats


def test_role_requests_filter_by_status(app, client, monkeypatch):
    seen = []
    monkeypatch.setattr(admin_api, "list_requests", lambda status: seen.append(status) or [])

    assert client.get("/api/admin/role-requests", headers=auth(app, 1)).status_code == 200
    assert client.get("/api/admin/role-requests?status=all", headers=auth(app, 1)).status_code == 200
    assert client.get("/api/admin/role-requests?status=NESTO", headers=auth(app, 1)).status_code == 422
    assert [s.value if s else None for s in seen] == ["PENDING", None]
