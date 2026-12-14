"""Staze, keš lista i profil autora (baza i Redis su zamenjeni)."""
import io
import json

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.models import (Difficulty, Role, Season, StartTime, Trail, TrailStep, TrailType)
from app.services import trail_cache
from app.services import trails as trail_service

from .conftest import FakeAuthRedis
from .test_auth import FakeUsers, make_user
from .test_health import TEST_CONFIG
from .test_users import PNG

TRAIL_DATA = {
    "name": " Midžor sa Babinog zuba ",
    "massif": "Stara planina",
    "trailType": "SUMMIT",
    "lengthKm": 14.5,
    "ascentM": 900,
    "highestPointM": 2169,
    "summitLat": 43.3922,
    "summitLon": 22.5819,
    "season": "SUMMER",
    "startTime": "EARLY_MORNING",
    "durationMinutes": 420,
    "difficulty": "DEMANDING",
    "groupSize": 6,
    "equipment": "Čvrste cipele, štapovi",
    "steps": [" Babin zub do grebena ", "Greben do Midžora"],
    "isMarked": True,
    "hasWater": True,
}


def make_trail(trail_id, author, lat=43.39, lon=22.58):
    trail = Trail(
        id=trail_id, author=author, author_id=author.id, name=f"Staza {trail_id}",
        massif="Stara planina", trail_type=TrailType.SUMMIT, length_km=10.0, ascent_m=500,
        highest_point_m=2000, summit_lat=lat, summit_lon=lon, season=Season.SUMMER,
        start_time=StartTime.MORNING, duration_minutes=240, difficulty=Difficulty.MODERATE,
        group_size=5, equipment="Cipele", is_marked=False, has_water=False, has_lodge=False,
        kid_friendly=False, pets_allowed=False,
    )
    trail.steps = [TrailStep(position=1, description="Početak")]
    return trail


class World:
    """Korisnici i staze u memoriji; beleži pozive koji bi išli u bazu."""

    def __init__(self, users):
        self.users = users
        self.trails = {}
        self.saved = []
        self.deleted = []
        self.images = []
        self.filters = None
        self.next_id = 100

    def load_trail(self, trail_id):
        return self.trails.get(trail_id)

    def save_new_trail(self, trail):
        trail.id = self.next_id
        trail.author_id = trail.author.id
        self.trails[trail.id] = trail
        self.saved.append(("new", trail, None))

    def save_trail(self, trail, old_coords=None):
        self.saved.append(("update", trail, old_coords))

    def delete_trail(self, trail):
        self.deleted.append(trail.id)
        self.trails.pop(trail.id)

    def replace_image(self, trail, content_type, data):
        self.images.append((trail.id, content_type, data))
        trail.image_id = 55

    def search(self, filters):
        self.filters = filters
        items = [(t, trail_service.TrailStats(4.5, 2, 1)) for t in self.trails.values()]
        return items, len(items)


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def users(monkeypatch):
    fake = FakeUsers()
    from app.services import auth as auth_service

    monkeypatch.setattr(auth_service, "load_user", fake.by_id.get)
    return fake


@pytest.fixture
def world(monkeypatch, users):
    world = World(users)
    monkeypatch.setattr(trail_service, "load_trail", world.load_trail)
    monkeypatch.setattr(trail_service, "save_new_trail", world.save_new_trail)
    monkeypatch.setattr(trail_service, "save_trail", world.save_trail)
    monkeypatch.setattr(trail_service, "delete_trail", world.delete_trail)
    monkeypatch.setattr(trail_service, "replace_trail_image", world.replace_image)
    monkeypatch.setattr(trail_service, "search_trails", world.search)
    monkeypatch.setattr(trail_service, "trail_stats", lambda trail_id: trail_service.TrailStats(4.0, 3, 2))
    monkeypatch.setattr(
        trail_service, "viewer_state",
        lambda user_id, trail_id: trail_service.ViewerState(rating=5, favorite=True),
    )
    return world


@pytest.fixture
def author(users):
    return users.add(make_user(user_id=1, role=Role.AUTHOR, email="autor@example.com"))


@pytest.fixture
def other_author(users):
    return users.add(make_user(user_id=2, role=Role.AUTHOR, email="drugi@example.com"))


@pytest.fixture
def hiker(users):
    return users.add(make_user(user_id=3, role=Role.HIKER, email="planinar@example.com"))


@pytest.fixture
def client(app, world):
    return app.test_client()


@pytest.fixture
def token(app):
    def make(user):
        with app.app_context():
            return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
    return make


@pytest.fixture
def trail(world, author):
    world.trails[7] = make_trail(7, author)
    return world.trails[7]


# ---------- čitanje ----------

def test_trail_routes_require_login(client):
    for path in ("/api/trails", "/api/trails/popular", "/api/trails/7", "/api/authors/top", "/api/authors/1"):
        assert client.get(path).status_code == 401


def test_list_passes_filters_and_returns_summaries(client, token, hiker, trail, world):
    response = client.get(
        "/api/trails?q=midžor&massif=Stara planina&difficulty=moderate&sort=rating&page=2&perPage=500",
        headers=token(hiker),
    )

    body = response.get_json()
    assert response.status_code == 200
    assert body["total"] == 1
    assert body["trails"][0]["name"] == "Staza 7"
    assert body["trails"][0]["ratingAvg"] == 4.5
    assert body["trails"][0]["author"]["id"] == 1
    assert "summitLat" not in body["trails"][0]
    assert world.filters.q == "midžor"
    assert world.filters.difficulty == Difficulty.MODERATE
    assert world.filters.sort == "rating"
    assert (world.filters.page, world.filters.per_page) == (2, 50)


@pytest.mark.parametrize("query", ["sort=najbolje", "difficulty=nemoguca", "trailType=x", "page=abc"])
def test_list_rejects_bad_query(client, token, hiker, query):
    assert client.get(f"/api/trails?{query}", headers=token(hiker)).status_code == 422


def test_trail_details(client, token, hiker, trail):
    body = client.get("/api/trails/7", headers=token(hiker)).get_json()["trail"]

    assert body["steps"] == ["Početak"]
    assert body["summitLat"] == 43.39
    assert body["ratingCount"] == 3
    assert body["favoriteCount"] == 2
    assert body["me"] == {"rating": 5, "favorite": True, "following": False}


def test_unknown_trail_is_404(client, token, hiker):
    response = client.get("/api/trails/999", headers=token(hiker))

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "trail_not_found"


# ---------- dodavanje ----------

def test_only_author_creates_trail(client, token, hiker, world):
    response = client.post("/api/trails", headers=token(hiker), json=TRAIL_DATA)

    assert response.status_code == 403
    assert world.saved == []


def test_author_creates_trail(client, token, author, world):
    response = client.post("/api/trails", headers=token(author), json=TRAIL_DATA)

    assert response.status_code == 201
    body = response.get_json()["trail"]
    assert body["name"] == "Midžor sa Babinog zuba"
    assert body["author"]["id"] == author.id
    assert body["steps"] == ["Babin zub do grebena", "Greben do Midžora"]
    assert body["isMarked"] is True and body["petsAllowed"] is False
    trail = world.saved[0][1]
    assert [(s.position, s.description) for s in trail.steps] == [
        (1, "Babin zub do grebena"), (2, "Greben do Midžora"),
    ]


@pytest.mark.parametrize("field, value", [
    ("summitLat", 91),
    ("summitLon", None),
    ("lengthKm", 0),
    ("difficulty", "NEMOGUCA"),
    ("steps", []),
    ("steps", ["   "]),
    ("name", ""),
    ("groupSize", "mnogo"),
])
def test_create_validates_fields(client, token, author, world, field, value):
    response = client.post("/api/trails", headers=token(author), json={**TRAIL_DATA, field: value})

    assert response.status_code == 422
    assert field in response.get_json()["error"]["details"]
    assert world.saved == []


# ---------- izmena i brisanje ----------

def test_other_author_cannot_change_trail(client, token, other_author, trail, world):
    headers = token(other_author)

    assert client.put("/api/trails/7", headers=headers, json=TRAIL_DATA).status_code == 403
    assert client.delete("/api/trails/7", headers=headers).status_code == 403
    assert world.saved == [] and world.deleted == []
    assert trail.name == "Staza 7"


def test_author_updates_own_trail_and_reports_moved_summit(client, token, author, trail, world):
    response = client.put("/api/trails/7", headers=token(author), json=TRAIL_DATA)

    assert response.status_code == 200
    assert trail.name == "Midžor sa Babinog zuba"
    assert len(trail.steps) == 2
    kind, saved, old_coords = world.saved[0]
    assert (kind, saved) == ("update", trail)
    assert old_coords == (43.39, 22.58)  # koordinate su promenjene, stari keš prognoze se briše


def test_update_without_moving_summit(client, token, author, world):
    world.trails[7] = make_trail(7, author, lat=TRAIL_DATA["summitLat"], lon=TRAIL_DATA["summitLon"])

    client.put("/api/trails/7", headers=token(author), json=TRAIL_DATA)

    assert world.saved[0][2] is None


def test_author_deletes_own_trail(client, token, author, trail, world):
    assert client.delete("/api/trails/7", headers=token(author)).status_code == 204
    assert world.deleted == [7]


def test_trail_image_upload(client, token, author, other_author, trail, world):
    def upload(user, data=PNG):
        return client.put(
            "/api/trails/7/image",
            headers=token(user),
            data={"image": (io.BytesIO(data), "staza.png")},
            content_type="multipart/form-data",
        )

    assert upload(other_author).status_code == 403
    assert upload(author, b"nije slika").status_code == 415
    response = upload(author)
    assert response.status_code == 200
    assert response.get_json()["trail"]["imageId"] == 55
    assert world.images == [(7, "image/png", PNG)]


# ---------- keš lista ----------

@pytest.fixture
def cache_redis(monkeypatch):
    fake = FakeAuthRedis()
    monkeypatch.setattr(trail_cache, "get_redis", lambda: fake)
    return fake


def test_list_is_computed_once_and_then_read_from_cache(cache_redis):
    calls = []

    def compute():
        calls.append(1)
        return [{"id": 1}]

    first = trail_cache.cached(trail_cache.POPULAR_TRAILS_KEY, 300, compute)
    second = trail_cache.cached(trail_cache.POPULAR_TRAILS_KEY, 300, compute)

    assert first == second == [{"id": 1}]
    assert calls == [1]
    assert cache_redis.ttl(trail_cache.POPULAR_TRAILS_KEY) == 300


def test_cache_expires_after_ttl(cache_redis):
    calls = []
    compute = lambda: calls.append(1) or []  # noqa: E731

    trail_cache.cached(trail_cache.TOP_AUTHORS_KEY, 600, compute)
    cache_redis.now += 601
    trail_cache.cached(trail_cache.TOP_AUTHORS_KEY, 600, compute)

    assert len(calls) == 2


def test_invalidate_deletes_both_lists(cache_redis):
    cache_redis.set(trail_cache.POPULAR_TRAILS_KEY, json.dumps([1]), ex=300)
    cache_redis.set(trail_cache.TOP_AUTHORS_KEY, json.dumps([2]), ex=600)

    trail_cache.invalidate_lists()

    assert not cache_redis.exists(trail_cache.POPULAR_TRAILS_KEY)
    assert not cache_redis.exists(trail_cache.TOP_AUTHORS_KEY)


def test_without_redis_list_is_computed_from_database(monkeypatch):
    def broken():
        raise ConnectionError("Redis ne radi")

    monkeypatch.setattr(trail_cache, "get_redis", broken)

    assert trail_cache.cached(trail_cache.POPULAR_TRAILS_KEY, 300, lambda: [{"id": 3}]) == [{"id": 3}]
    trail_cache.invalidate_lists()  # ne baca grešku


def test_popular_route_uses_cache(client, token, hiker, cache_redis, monkeypatch):
    calls = []
    monkeypatch.setattr(
        trail_service, "compute_popular_trails", lambda: calls.append(1) or [{"id": 7}]
    )

    for _ in range(2):
        body = client.get("/api/trails/popular", headers=token(hiker)).get_json()
        assert body["trails"] == [{"id": 7}]
    assert calls == [1]


# ---------- autori ----------

def test_top_authors(client, token, hiker, cache_redis, monkeypatch):
    authors = [{"id": i, "ratingAvg": 5 - i / 10} for i in range(12)]
    monkeypatch.setattr(trail_service, "compute_top_authors", lambda: authors)

    body = client.get("/api/authors/top", headers=token(hiker)).get_json()

    assert body["authors"] == authors[:10]
    assert trail_service.top_authors(5) == authors[:5]  # za PDF izveštaj


def test_author_profile(client, token, hiker, author, monkeypatch):
    profile = trail_service.AuthorProfile(
        user=author,
        trails=[(make_trail(7, author), trail_service.TrailStats(4.5, 2, 1))],
        rating_avg=4.5,
        rating_count=2,
        highest_summit={"trailId": 9, "trailName": "Midžor", "highestPointM": 2169, "hikedOn": "2026-07-01"},
    )
    monkeypatch.setattr(trail_service, "load_author_profile", lambda author_id: profile)

    body = client.get("/api/authors/1", headers=token(hiker)).get_json()["author"]

    assert body["firstName"] == "Pera"
    assert body["trailCount"] == 1
    assert body["ratingAvg"] == 4.5
    assert body["highestSummit"]["highestPointM"] == 2169
    assert body["trails"][0]["id"] == 7
    assert "email" not in body and "street" not in body


def test_unknown_author_is_404(client, token, hiker, monkeypatch):
    monkeypatch.setattr(trail_service, "load_author_profile", lambda author_id: None)

    response = client.get("/api/authors/5", headers=token(hiker))

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "author_not_found"
