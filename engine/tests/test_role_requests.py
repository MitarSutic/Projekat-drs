"""Zahtev za ulogu autora, odluka admina i imejl o odluci (baza, Redis i SMTP su zamenjeni)."""
import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import admin as admin_api
from app.api import role_requests as requests_api
from app.models import Role, RoleRequest, RoleRequestStatus
from app.services import auth as auth_service
from app.services import mail
from app.services import role_requests as role_service
from worker.jobs import HANDLERS

from .test_auth import FakeUsers, make_user
from .test_health import TEST_CONFIG


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


class World:
    """Korisnici, zahtevi, poslati događaji i poslovi u memoriji."""

    def __init__(self):
        self.users = FakeUsers()
        self.requests = {}
        self.notified = []   # zahtevi poslati adminima uživo
        self.jobs = []       # poslovi dodati u red

    def save_request(self, role_request):
        role_request.id = len(self.requests) + 1
        self.requests[role_request.id] = role_request

    def find_pending(self, user_id):
        return next(
            (r for r in self.requests.values()
             if r.user.id == user_id and r.status == RoleRequestStatus.PENDING),
            None,
        )


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setattr(auth_service, "load_user", w.users.by_id.get)
    monkeypatch.setattr(requests_api, "find_pending", w.find_pending)
    monkeypatch.setattr(requests_api, "save_request", w.save_request)
    monkeypatch.setattr(role_service, "notify_admins", w.notified.append)
    monkeypatch.setattr(role_service, "commit", lambda: None)
    monkeypatch.setattr(role_service, "enqueue", lambda job_type, payload: w.jobs.append((job_type, payload)))
    monkeypatch.setattr(admin_api, "load_request", w.requests.get)
    return w


@pytest.fixture
def people(world):
    return {
        "hiker": world.users.add(make_user(user_id=1, role=Role.HIKER, email="pera@example.com")),
        "author": world.users.add(make_user(user_id=2, role=Role.AUTHOR, email="ana@example.com")),
        "admin": world.users.add(make_user(user_id=3, role=Role.ADMIN, email="admin@example.com")),
    }


@pytest.fixture
def headers(app, people):
    with app.app_context():
        return {
            name: {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
            for name, user in people.items()
        }


@pytest.fixture
def client(app, world):
    return app.test_client()


def pending_request(world, user):
    role_request = RoleRequest(user=user, status=RoleRequestStatus.PENDING)
    world.save_request(role_request)
    return role_request


# ---------- slanje zahteva ----------

def test_hiker_sends_request_and_admins_are_notified(client, world, headers):
    response = client.post("/api/role-requests", headers=headers["hiker"])

    body = response.get_json()["request"]
    assert response.status_code == 201
    assert body["status"] == "PENDING" and body["user"]["email"] == "pera@example.com"
    assert [r.id for r in world.notified] == [body["id"]]


def test_only_one_pending_request(client, headers):
    client.post("/api/role-requests", headers=headers["hiker"])

    response = client.post("/api/role-requests", headers=headers["hiker"])

    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "request_pending"


def test_author_cannot_send_request(client, headers):
    assert client.post("/api/role-requests", headers=headers["author"]).status_code == 403


def test_my_latest_request(client, world, people, headers, monkeypatch):
    role_request = pending_request(world, people["hiker"])
    monkeypatch.setattr(requests_api, "find_latest", lambda user_id: role_request)

    body = client.get("/api/role-requests/me", headers=headers["hiker"]).get_json()

    assert body["request"]["id"] == role_request.id


# ---------- odluka admina ----------

def test_only_admin_decides(client, world, people, headers):
    role_request = pending_request(world, people["hiker"])

    response = client.post(f"/api/admin/role-requests/{role_request.id}/approve", headers=headers["author"])

    assert response.status_code == 403
    assert people["hiker"].role == Role.HIKER


def test_approve_makes_author_and_sends_email(client, world, people, headers):
    role_request = pending_request(world, people["hiker"])

    response = client.post(f"/api/admin/role-requests/{role_request.id}/approve", headers=headers["admin"])

    assert response.status_code == 200
    assert role_request.status == RoleRequestStatus.APPROVED and role_request.decided_at
    assert people["hiker"].role == Role.AUTHOR
    job_type, email = world.jobs[0]
    assert job_type == "send_email" and email["to"] == "pera@example.com"
    assert "odobren" in email["subject"]


def test_reject_needs_reason(client, world, people, headers):
    role_request = pending_request(world, people["hiker"])

    response = client.post(
        f"/api/admin/role-requests/{role_request.id}/reject", headers=headers["admin"], json={"reason": "  "}
    )

    assert response.status_code == 422
    assert "reason" in response.get_json()["error"]["details"]
    assert role_request.status == RoleRequestStatus.PENDING and world.jobs == []


def test_reject_saves_reason_and_emails_it(client, world, people, headers):
    role_request = pending_request(world, people["hiker"])

    response = client.post(
        f"/api/admin/role-requests/{role_request.id}/reject",
        headers=headers["admin"],
        json={"reason": "Nema dovoljno iskustva."},
    )

    assert response.status_code == 200
    assert role_request.status == RoleRequestStatus.REJECTED
    assert role_request.rejection_reason == "Nema dovoljno iskustva."
    assert people["hiker"].role == Role.HIKER
    assert "Nema dovoljno iskustva." in world.jobs[0][1]["body"]


def test_decided_request_cannot_be_decided_again(client, world, people, headers):
    role_request = pending_request(world, people["hiker"])
    client.post(f"/api/admin/role-requests/{role_request.id}/approve", headers=headers["admin"])

    response = client.post(
        f"/api/admin/role-requests/{role_request.id}/reject", headers=headers["admin"], json={"reason": "x"}
    )

    assert response.status_code == 409


def test_unknown_request_is_404(client, headers):
    assert client.post("/api/admin/role-requests/99/approve", headers=headers["admin"]).status_code == 404


# ---------- imejl (worker) ----------

class FakeSMTP:
    sent = []

    def __init__(self, host, port, timeout):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self):
        pass

    def login(self, user, password):
        pass

    def send_message(self, message):
        FakeSMTP.sent.append(message)


def test_send_email_job_uses_smtp(app, monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    app.config.update(MAIL_SERVER="smtp.test", MAIL_USERNAME="u", MAIL_PASSWORD="p")

    with app.app_context():
        HANDLERS["send_email"]("job1", {"to": "pera@example.com", "subject": "Naslov", "body": "Tekst"})

    assert len(FakeSMTP.sent) == 1
    assert FakeSMTP.sent[0]["To"] == "pera@example.com" and FakeSMTP.sent[0]["Subject"] == "Naslov"


def test_without_mail_server_email_is_only_logged(app, monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    app.config.update(MAIL_SERVER="")

    with app.app_context():
        mail.send_mail("pera@example.com", "Naslov", "Tekst")

    assert FakeSMTP.sent == []
