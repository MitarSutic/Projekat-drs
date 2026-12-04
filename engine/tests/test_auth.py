"""Registracija, prijava, blokada, odjava i provera uloga (baza i Redis su zamenjeni)."""
import itertools
from datetime import date

import jwt as pyjwt

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import auth as auth_api
from app.models import Gender, Role, User
from app.services import auth as auth_service
from app.services.auth import role_required

from .test_health import TEST_CONFIG

PASSWORD = "Lozinka123"

REGISTER_DATA = {
    "firstName": " Pera ",
    "lastName": "Perić",
    "email": "Pera@Example.com",
    "password": PASSWORD,
    "birthDate": "1999-05-20",
    "gender": "MALE",
    "country": "Srbija",
    "street": "Bulevar oslobođenja",
    "streetNumber": "12a",
}


def make_user(user_id=1, role=Role.HIKER, email="pera@example.com"):
    user = User(
        id=user_id, first_name="Pera", last_name="Perić", email=email,
        birth_date=date(1999, 5, 20), gender=Gender.MALE, country="Srbija",
        street="Bulevar oslobođenja", street_number="12a", role=role,
    )
    user.set_password(PASSWORD)
    return user


class FakeUsers:
    """Tabela korisnika u memoriji."""

    def __init__(self):
        self.by_id = {}
        self.ids = itertools.count(1)

    def add(self, user):
        if user.id is None:
            user.id = next(self.ids)
        self.by_id[user.id] = user
        return user

    def find_by_email(self, email):
        return next((u for u in self.by_id.values() if u.email == email), None)


@pytest.fixture
def app():
    app = create_app(TEST_CONFIG)

    # rute samo za test uloga
    @app.get("/test/any")
    @role_required()
    def any_user():
        return {"ok": True}

    @app.get("/test/admin")
    @role_required(Role.ADMIN)
    def admin_only():
        return {"ok": True}

    return app


@pytest.fixture
def users(monkeypatch):
    fake = FakeUsers()
    monkeypatch.setattr(auth_api, "find_user_by_email", fake.find_by_email)
    monkeypatch.setattr(auth_api, "save_user", fake.add)
    monkeypatch.setattr(auth_service, "load_user", fake.by_id.get)
    return fake


@pytest.fixture
def client(app, users):
    return app.test_client()


def login(client, password=PASSWORD, email="pera@example.com"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# ---------- registracija ----------

def test_register_creates_hiker_and_returns_token(client, users):
    response = client.post("/api/auth/register", json=REGISTER_DATA)

    body = response.get_json()
    assert response.status_code == 201
    assert body["token"]
    assert body["user"]["role"] == "HIKER"
    assert body["user"]["firstName"] == "Pera"          # razmaci obrisani
    assert body["user"]["email"] == "pera@example.com"  # mala slova
    assert "password" not in body["user"] and "passwordHash" not in body["user"]

    saved = users.by_id[body["user"]["id"]]
    assert saved.password_hash != PASSWORD and saved.check_password(PASSWORD)


def test_register_ignores_role_from_request(client):
    response = client.post("/api/auth/register", json={**REGISTER_DATA, "role": "ADMIN"})

    assert response.get_json()["user"]["role"] == "HIKER"


def test_register_validates_fields(client):
    bad = {**REGISTER_DATA, "email": "nije-email", "password": "kratka",
           "gender": "X", "birthDate": "2999-01-01"}
    del bad["firstName"]

    response = client.post("/api/auth/register", json=bad)

    details = response.get_json()["error"]["details"]
    assert response.status_code == 422
    assert set(details) == {"firstName", "email", "password", "gender", "birthDate"}


def test_register_rejects_taken_email(client, users):
    users.add(make_user())

    response = client.post("/api/auth/register", json=REGISTER_DATA)

    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "email_taken"


# ---------- prijava i blokada ----------

def test_login_returns_token_and_user(client, users):
    users.add(make_user())

    response = login(client, email="  PERA@example.com ")

    body = response.get_json()
    assert response.status_code == 200
    assert body["token"] and body["user"]["id"] == 1


def test_wrong_password_reports_attempts_left(client, users):
    users.add(make_user())

    response = login(client, password="pogresna")

    error = response.get_json()["error"]
    assert response.status_code == 401
    assert error["code"] == "invalid_credentials"
    assert error["details"]["attemptsLeft"] == 2


def test_unknown_email_gets_same_answer(client):
    response = login(client, email="niko@example.com")

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "invalid_credentials"


def test_third_failure_locks_account_for_15_minutes(client, users, auth_redis):
    users.add(make_user())

    codes = [login(client, password="pogresna").status_code for _ in range(3)]
    fourth = login(client)  # čak i sa ispravnom lozinkom

    assert codes == [401, 401, 429]
    assert fourth.status_code == 429
    assert fourth.get_json()["error"]["code"] == "account_locked"

    auth_redis.now += 15 * 60  # prođe 15 minuta
    assert login(client).status_code == 200


def test_successful_login_resets_failures(client, users):
    users.add(make_user())

    login(client, password="pogresna")
    login(client, password="pogresna")
    assert login(client).status_code == 200

    # brojač je od nule: dve nove greške ne zaključavaju
    login(client, password="pogresna")
    assert login(client, password="pogresna").status_code == 401


def test_login_rejects_too_long_input(client):
    response = client.post(
        "/api/auth/login", json={"email": "a" * 250 + "@x.com", "password": "p" * 256}
    )

    details = response.get_json()["error"]["details"]
    assert response.status_code == 422
    assert set(details) == {"email", "password"}


def test_token_is_valid_for_8_hours_by_default(monkeypatch):
    monkeypatch.delenv("JWT_ACCESS_TOKEN_HOURS", raising=False)
    app = create_app(TEST_CONFIG)

    with app.app_context():
        token = create_access_token(identity="1")

    claims = pyjwt.decode(token, options={"verify_signature": False})
    assert claims["exp"] - claims["iat"] == 8 * 60 * 60


# ---------- odjava ----------

def test_logout_revokes_token(client, users):
    users.add(make_user())
    token = login(client).get_json()["token"]

    assert client.get("/test/any", headers=bearer(token)).status_code == 200
    assert client.post("/api/auth/logout", headers=bearer(token)).status_code == 204

    response = client.get("/test/any", headers=bearer(token))
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "token_revoked"


def test_logout_requires_login(client):
    assert client.post("/api/auth/logout").status_code == 401


# ---------- uloge ----------

def token_for(app, user_id):
    with app.app_context():
        return create_access_token(identity=str(user_id))


def test_role_required_without_token_is_401(client):
    assert client.get("/test/admin").status_code == 401


def test_role_required_rejects_wrong_role(app, client, users):
    users.add(make_user(user_id=5, role=Role.HIKER))

    response = client.get("/test/admin", headers=bearer(token_for(app, 5)))

    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "forbidden"


def test_role_required_allows_matching_role(app, client, users):
    users.add(make_user(user_id=6, role=Role.ADMIN, email="admin@example.com"))

    assert client.get("/test/admin", headers=bearer(token_for(app, 6))).status_code == 200


def test_deleted_user_token_is_rejected(app, client):
    response = client.get("/test/any", headers=bearer(token_for(app, 999)))

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "user_not_found"
