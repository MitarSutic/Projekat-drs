"""Dnevnik prelazaka i rekord staze (baza je zamenjena)."""
import io
import itertools
from datetime import date, timedelta

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import hikes as hikes_api
from app.models import HikeLog, Trail, WeatherCondition
from app.services import auth as auth_service

from .test_auth import FakeUsers, make_user
from .test_health import TEST_CONFIG

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100

HIKE_DATA = {"hikedOn": "2026-10-04", "durationMinutes": 275, "distanceKm": 10.2, "weather": "SUNNY"}


class World:
    """Korisnici, staze i prelasci u memoriji; pamti šta bi otišlo u bazu."""

    def __init__(self):
        self.users = FakeUsers()
        self.trails = {}
        self.hikes = {}
        self.deleted = []   # id-jevi obrisanih zapisa
        self.images = []    # (id zapisa, tip slike)
        self.notified = []  # prelasci o kojima su obavešteni pratioci
        self.ids = itertools.count(1)

    def add_trail(self, trail_id=1, length_km=10.0):
        trail = Trail(id=trail_id, name="Midžor sa Dojkinaca", massif="Stara planina", length_km=length_km)
        self.trails[trail_id] = trail
        return trail

    def add_hike(self, user, trail, minutes, km, hiked_on=date(2026, 10, 4)):
        hike = HikeLog(
            user_id=user.id, user=user, trail_id=trail.id, trail=trail, hiked_on=hiked_on,
            duration_minutes=minutes, distance_km=km, weather=WeatherCondition.SUNNY,
        )
        self.save_hike(hike)
        return hike

    def save_hike(self, hike):
        hike.id = next(self.ids)
        self.hikes[hike.id] = hike

    def _newest_first(self, hikes):
        return sorted(hikes, key=lambda h: (h.hiked_on, h.id), reverse=True)

    def trail_hikes(self, trail_id):
        return self._newest_first(h for h in self.hikes.values() if h.trail_id == trail_id)

    def user_hikes(self, user_id):
        return self._newest_first(h for h in self.hikes.values() if h.user_id == user_id)

    def delete_hike(self, hike):
        del self.hikes[hike.id]
        self.deleted.append(hike.id)

    def replace_image(self, hike, content_type, data):
        hike.image_id = 50
        self.images.append((hike.id, content_type))


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setattr(auth_service, "load_user", w.users.by_id.get)
    monkeypatch.setattr(hikes_api, "load_trail", w.trails.get)
    monkeypatch.setattr(hikes_api, "list_trail_hikes", w.trail_hikes)
    monkeypatch.setattr(hikes_api, "list_user_hikes", w.user_hikes)
    monkeypatch.setattr(hikes_api, "load_hike", w.hikes.get)
    monkeypatch.setattr(hikes_api, "save_hike", w.save_hike)
    monkeypatch.setattr(hikes_api, "save_changes", lambda: None)
    monkeypatch.setattr(hikes_api, "delete_hike", w.delete_hike)
    monkeypatch.setattr(hikes_api, "replace_hike_image", w.replace_image)
    monkeypatch.setattr(hikes_api, "notify_followers", w.notified.append)
    return w


@pytest.fixture
def people(world):
    return {
        "pera": world.users.add(make_user(user_id=1, email="pera@example.com")),
        "mika": world.users.add(make_user(user_id=2, email="mika@example.com")),
    }


@pytest.fixture
def headers(app, people):
    with app.app_context():
        return {
            name: {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
            for name, user in people.items()
        }


@pytest.fixture
def trail(world):
    return world.add_trail(trail_id=1, length_km=10.0)


@pytest.fixture
def client(app, world):
    return app.test_client()


# ---------- prijava ----------

def test_hike_routes_require_login(client, trail):
    requests = [
        ("get", "/api/trails/1/hikes"),
        ("post", "/api/trails/1/hikes"),
        ("get", "/api/me/hikes"),
        ("put", "/api/hikes/1"),
        ("delete", "/api/hikes/1"),
        ("put", "/api/hikes/1/image"),
    ]
    for method, url in requests:
        assert getattr(client, method)(url).status_code == 401, url


# ---------- beleženje prelaska ----------

def test_create_hike(client, world, headers, trail):
    response = client.post("/api/trails/1/hikes", headers=headers["pera"], json=HIKE_DATA)

    body = response.get_json()["hike"]
    assert response.status_code == 201
    assert body["durationMinutes"] == 275 and body["distanceKm"] == 10.2
    assert body["weather"] == "SUNNY" and body["hikedOn"] == "2026-10-04"
    assert body["user"]["id"] == 1 and "email" not in body["user"]
    assert body["trail"] == {"id": 1, "name": "Midžor sa Dojkinaca", "massif": "Stara planina"}
    saved = world.hikes[body["id"]]
    assert saved.user_id == 1 and saved.trail_id == 1 and saved.hiked_on == date(2026, 10, 4)
    assert world.notified == [saved]


def test_hike_is_saved_even_if_notifying_fails(client, world, headers, trail, monkeypatch):
    def broken(hike):
        raise RuntimeError("baza ne radi")

    monkeypatch.setattr(hikes_api, "notify_followers", broken)

    response = client.post("/api/trails/1/hikes", headers=headers["pera"], json=HIKE_DATA)

    assert response.status_code == 201
    assert len(world.hikes) == 1


@pytest.mark.parametrize("field, value", [
    ("hikedOn", (date.today() + timedelta(days=1)).isoformat()),  # u budućnosti
    ("hikedOn", None),
    ("durationMinutes", 0),
    ("durationMinutes", 90.5),  # samo celi minuti
    ("distanceKm", -1),
    ("weather", "WINDY"),
])
def test_create_hike_validates_fields(client, world, headers, trail, field, value):
    response = client.post("/api/trails/1/hikes", headers=headers["pera"], json={**HIKE_DATA, field: value})

    assert response.status_code == 422
    assert field in response.get_json()["error"]["details"]
    assert world.hikes == {}


def test_create_hike_on_unknown_trail_is_404(client, world, headers):
    response = client.post("/api/trails/99/hikes", headers=headers["pera"], json=HIKE_DATA)

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "trail_not_found"
    assert world.hikes == {}


# ---------- lista prelazaka staze i rekord ----------

def test_trail_hikes_and_record(client, world, people, headers, trail):
    short_cut = world.add_hike(people["pera"], trail, minutes=100, km=5.0)   # brži, ali prekratak
    record = world.add_hike(people["mika"], trail, minutes=250, km=9.5)      # tačno 95% dužine
    world.add_hike(people["pera"], trail, minutes=300, km=10.1)

    body = client.get("/api/trails/1/hikes", headers=headers["pera"]).get_json()

    assert len(body["hikes"]) == 3
    assert body["record"]["id"] == record.id != short_cut.id
    assert body["record"]["user"]["id"] == 2
    assert body["recordMinDistanceKm"] == 9.5


def test_record_is_null_without_long_enough_hike(client, world, people, headers, trail):
    world.add_hike(people["pera"], trail, minutes=100, km=5.0)

    body = client.get("/api/trails/1/hikes", headers=headers["pera"]).get_json()

    assert len(body["hikes"]) == 1
    assert body["record"] is None


def test_pick_record_prefers_earlier_hike_on_equal_time(world, people, trail):
    later = world.add_hike(people["pera"], trail, minutes=240, km=10.0, hiked_on=date(2026, 10, 9))
    earlier = world.add_hike(people["mika"], trail, minutes=240, km=10.0, hiked_on=date(2026, 9, 1))

    assert hikes_api.pick_record([later, earlier], trail.length_km) is earlier
    assert hikes_api.pick_record([], trail.length_km) is None


def test_trail_hikes_unknown_trail_is_404(client, headers):
    assert client.get("/api/trails/99/hikes", headers=headers["pera"]).status_code == 404


# ---------- moji zapisi: pregled, izmena, brisanje ----------

def test_my_hikes_returns_only_mine(client, world, people, headers, trail):
    mine = world.add_hike(people["pera"], trail, minutes=200, km=10.0)
    world.add_hike(people["mika"], trail, minutes=220, km=10.0)

    body = client.get("/api/me/hikes", headers=headers["pera"]).get_json()

    assert [hike["id"] for hike in body["hikes"]] == [mine.id]


def test_owner_updates_hike(client, world, people, headers, trail):
    hike = world.add_hike(people["pera"], trail, minutes=200, km=10.0)
    data = {**HIKE_DATA, "durationMinutes": 185, "weather": "FOG"}

    response = client.put(f"/api/hikes/{hike.id}", headers=headers["pera"], json=data)

    assert response.status_code == 200
    assert hike.duration_minutes == 185 and hike.weather == WeatherCondition.FOG
    assert response.get_json()["hike"]["durationMinutes"] == 185
    assert world.notified == []  # o izmeni se pratioci ne obaveštavaju


def test_other_user_cannot_change_or_delete_hike(client, world, people, headers, trail):
    hike = world.add_hike(people["pera"], trail, minutes=200, km=10.0)

    update = client.put(f"/api/hikes/{hike.id}", headers=headers["mika"], json={**HIKE_DATA, "durationMinutes": 1})
    delete = client.delete(f"/api/hikes/{hike.id}", headers=headers["mika"])

    assert update.status_code == delete.status_code == 403
    assert update.get_json()["error"]["code"] == "not_hike_owner"
    assert hike.duration_minutes == 200 and hike.id in world.hikes


def test_unknown_hike_is_404(client, headers):
    assert client.put("/api/hikes/99", headers=headers["pera"], json=HIKE_DATA).status_code == 404
    assert client.delete("/api/hikes/99", headers=headers["pera"]).status_code == 404


def test_owner_deletes_hike(client, world, people, headers, trail):
    hike = world.add_hike(people["pera"], trail, minutes=200, km=10.0)

    response = client.delete(f"/api/hikes/{hike.id}", headers=headers["pera"])

    assert response.status_code == 204
    assert world.deleted == [hike.id]


# ---------- slika prelaska ----------

def put_image(client, headers, hike_id, data, name="slika.png"):
    return client.put(
        f"/api/hikes/{hike_id}/image",
        headers=headers,
        data={"image": (io.BytesIO(data), name)},
        content_type="multipart/form-data",
    )


def test_hike_image_upload(client, world, people, headers, trail):
    hike = world.add_hike(people["pera"], trail, minutes=200, km=10.0)

    assert put_image(client, headers["mika"], hike.id, PNG).status_code == 403
    assert put_image(client, headers["pera"], hike.id, b"nije slika").status_code == 415

    response = put_image(client, headers["pera"], hike.id, PNG)

    assert response.status_code == 200
    assert response.get_json()["hike"]["imageId"] == 50
    assert world.images == [(hike.id, "image/png")]
