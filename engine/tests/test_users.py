"""Profil korisnika, slika profila i čitanje slika (baza i Redis su zamenjeni)."""
import io

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import images as images_api
from app.api import users as users_api
from app.models import Image, Role

from .test_auth import PASSWORD, REGISTER_DATA, FakeUsers, make_user
from .test_health import TEST_CONFIG

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
JPG = b"\xff\xd8\xff\xe0" + b"0" * 100

PROFILE_DATA = {key: value for key, value in REGISTER_DATA.items() if key != "password"}


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def users(monkeypatch):
    fake = FakeUsers()
    from app.api import auth as auth_api
    from app.services import auth as auth_service

    monkeypatch.setattr(auth_api, "find_user_by_email", fake.find_by_email)
    monkeypatch.setattr(auth_service, "load_user", fake.by_id.get)
    monkeypatch.setattr(users_api, "save_changes", lambda: None)
    return fake


@pytest.fixture
def pera(users):
    return users.add(make_user(user_id=1))


@pytest.fixture
def client(app, users):
    return app.test_client()


@pytest.fixture
def auth(app, pera):
    with app.app_context():
        return {"Authorization": f"Bearer {create_access_token(identity=str(pera.id))}"}


def put_avatar(client, auth, data, name="slika.png"):
    return client.put(
        "/api/users/me/avatar",
        headers=auth,
        data={"avatar": (io.BytesIO(data), name)},
        content_type="multipart/form-data",
    )


# ---------- podaci profila ----------

def test_get_me_requires_login(client):
    assert client.get("/api/users/me").status_code == 401


def test_get_me_returns_profile(client, auth):
    body = client.get("/api/users/me", headers=auth).get_json()

    assert body["user"]["email"] == "pera@example.com"
    assert body["user"]["birthDate"] == "1999-05-20"
    assert body["user"]["streetNumber"] == "12a"


def test_update_me_changes_data_but_not_role(client, auth, pera):
    data = {**PROFILE_DATA, "firstName": "Petar", "country": "Crna Gora", "role": "ADMIN"}

    response = client.put("/api/users/me", headers=auth, json=data)

    assert response.status_code == 200
    assert response.get_json()["user"]["firstName"] == "Petar"
    assert pera.country == "Crna Gora"
    assert pera.role == Role.HIKER


def test_update_me_validates_fields(client, auth):
    response = client.put("/api/users/me", headers=auth, json={**PROFILE_DATA, "lastName": ""})

    assert response.status_code == 422
    assert "lastName" in response.get_json()["error"]["details"]


def test_update_me_rejects_taken_email(client, auth, users):
    users.add(make_user(user_id=2, email="mika@example.com"))

    response = client.put("/api/users/me", headers=auth, json={**PROFILE_DATA, "email": "mika@example.com"})

    assert response.status_code == 409


def test_change_password_needs_correct_current_password(client, auth, pera):
    data = {**PROFILE_DATA, "currentPassword": "pogresna", "newPassword": "NovaLozinka1"}

    response = client.put("/api/users/me", headers=auth, json=data)

    assert response.status_code == 422
    assert "currentPassword" in response.get_json()["error"]["details"]
    assert pera.check_password(PASSWORD)


def test_change_password(client, auth, pera):
    data = {**PROFILE_DATA, "currentPassword": PASSWORD, "newPassword": "NovaLozinka1"}

    assert client.put("/api/users/me", headers=auth, json=data).status_code == 200
    assert pera.check_password("NovaLozinka1")


# ---------- slika profila ----------

@pytest.fixture
def saved_avatars(monkeypatch):
    saved = []

    def fake_replace(user, content_type, data):
        saved.append((content_type, data))
        user.avatar_image_id = 10

    monkeypatch.setattr(users_api, "replace_avatar", fake_replace)
    return saved


@pytest.mark.parametrize("data, content_type", [(PNG, "image/png"), (JPG, "image/jpeg")])
def test_avatar_accepts_png_and_jpg(client, auth, saved_avatars, data, content_type):
    response = put_avatar(client, auth, data)

    assert response.status_code == 200
    assert response.get_json()["user"]["avatarImageId"] == 10
    assert saved_avatars == [(content_type, data)]


def test_avatar_rejects_other_files(client, auth, saved_avatars):
    # ime kaže .png, ali sadržaj nije slika
    response = put_avatar(client, auth, b"<html>ne</html>", name="lazna.png")

    assert response.status_code == 415
    assert saved_avatars == []


def test_avatar_rejects_more_than_5_mb(client, auth, saved_avatars):
    response = put_avatar(client, auth, PNG + b"0" * (5 * 1024 * 1024))

    assert response.status_code == 413
    assert saved_avatars == []


def test_avatar_requires_file(client, auth):
    response = client.put("/api/users/me/avatar", headers=auth, data={}, content_type="multipart/form-data")

    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "image_missing"


# ---------- čitanje slike ----------

def test_image_is_public_and_returns_bytes(client, monkeypatch):
    monkeypatch.setattr(images_api, "load_image", lambda image_id: Image(id=image_id, content_type="image/png", data=PNG))

    response = client.get("/api/images/10")

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data == PNG


def test_unknown_image_is_404(client, monkeypatch):
    monkeypatch.setattr(images_api, "load_image", lambda image_id: None)

    assert client.get("/api/images/99").status_code == 404
