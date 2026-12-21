"""Ocene, omiljene, praćenje, komentari i imejl autoru staze (baza i red poslova su zamenjeni)."""
import io
import itertools

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import interactions as interactions_api
from app.models import Comment, Favorite, Follow, Role, Trail
from app.services import auth as auth_service
from app.services.trails import TrailStats

from .test_auth import FakeUsers, make_user
from .test_health import TEST_CONFIG

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100

COMMENT_DATA = {"title": "  Odlična tura  ", "text": "Lep uspon, vidik sa vrha je nagrada."}


class World:
    """Korisnici, staze, ocene, omiljene, praćenja, komentari i poslovi u memoriji."""

    def __init__(self):
        self.users = FakeUsers()
        self.trails = {}
        self.ratings = {}    # (korisnik, staza) -> ocena
        self.favorites = []  # parovi (korisnik, staza), redom kako su upisani
        self.invalidated = 0  # koliko puta su obrisane keširane liste
        self.follows = []    # parovi (korisnik, staza), redom kako su upisani
        self.comments = {}
        self.images = []     # (id komentara, tip slike)
        self.jobs = []       # poslovi dodati u red
        self.ids = itertools.count(1)

    def add_trail(self, author, trail_id=1):
        trail = Trail(id=trail_id, name="Pančićev vrh sa Brzeća", author_id=author.id, author=author)
        self.trails[trail_id] = trail
        return trail

    def save_rating(self, user_id, trail_id, value):
        self.ratings[(user_id, trail_id)] = value

    def find_favorite(self, user_id, trail_id):
        if (user_id, trail_id) in self.favorites:
            return Favorite(user_id=user_id, trail_id=trail_id)
        return None

    def add_favorite(self, user_id, trail_id):
        self.favorites.append((user_id, trail_id))

    def remove_favorite(self, user_id, trail_id):
        self.favorites = [pair for pair in self.favorites if pair != (user_id, trail_id)]

    def trail_stats(self, trail_id):
        values = [value for (_, rated), value in self.ratings.items() if rated == trail_id]
        return TrailStats(
            rating_avg=sum(values) / len(values) if values else None,
            rating_count=len(values),
            favorite_count=sum(1 for _, favorite in self.favorites if favorite == trail_id),
        )

    def favorite_trails(self, user_id):
        mine = [trail_id for owner, trail_id in self.favorites if owner == user_id]
        return [(self.trails[trail_id], self.trail_stats(trail_id)) for trail_id in reversed(mine)]

    def invalidate_lists(self):
        self.invalidated += 1

    def find_follow(self, user_id, trail_id):
        if (user_id, trail_id) in self.follows:
            return Follow(user_id=user_id, trail_id=trail_id)
        return None

    def add_follow(self, user_id, trail_id):
        self.follows.append((user_id, trail_id))

    def remove_follow(self, user_id, trail_id):
        self.follows = [pair for pair in self.follows if pair != (user_id, trail_id)]

    def add_comment(self, user, trail, title="Naslov", text="Tekst"):
        comment = Comment(user_id=user.id, user=user, trail_id=trail.id, trail=trail, title=title, text=text)
        self.save_comment(comment)
        return comment

    def save_comment(self, comment):
        comment.id = next(self.ids)
        self.comments[comment.id] = comment

    def list_comments(self, trail_id):
        found = [c for c in self.comments.values() if c.trail_id == trail_id]
        return sorted(found, key=lambda c: c.id, reverse=True)

    def replace_image(self, comment, content_type, data):
        comment.image_id = 70
        self.images.append((comment.id, content_type))


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setattr(auth_service, "load_user", w.users.by_id.get)
    monkeypatch.setattr(interactions_api, "load_trail", w.trails.get)
    monkeypatch.setattr(interactions_api, "save_rating", w.save_rating)
    monkeypatch.setattr(interactions_api, "find_favorite", w.find_favorite)
    monkeypatch.setattr(interactions_api, "add_favorite", w.add_favorite)
    monkeypatch.setattr(interactions_api, "remove_favorite", w.remove_favorite)
    monkeypatch.setattr(interactions_api, "trail_stats", w.trail_stats)
    monkeypatch.setattr(interactions_api, "favorite_trails", w.favorite_trails)
    monkeypatch.setattr(interactions_api, "invalidate_lists", w.invalidate_lists)
    monkeypatch.setattr(interactions_api, "find_follow", w.find_follow)
    monkeypatch.setattr(interactions_api, "add_follow", w.add_follow)
    monkeypatch.setattr(interactions_api, "remove_follow", w.remove_follow)
    monkeypatch.setattr(interactions_api, "list_comments", w.list_comments)
    monkeypatch.setattr(interactions_api, "load_comment", w.comments.get)
    monkeypatch.setattr(interactions_api, "save_comment", w.save_comment)
    monkeypatch.setattr(interactions_api, "replace_comment_image", w.replace_image)
    monkeypatch.setattr(interactions_api, "enqueue", lambda job_type, payload: w.jobs.append((job_type, payload)))
    return w


@pytest.fixture
def people(world):
    author = make_user(user_id=1, role=Role.AUTHOR, email="marko@example.com")
    author.first_name, author.last_name = "Marko", "Petrović"
    return {
        "author": world.users.add(author),
        "pera": world.users.add(make_user(user_id=2, email="pera@example.com")),
        "mika": world.users.add(make_user(user_id=3, email="mika@example.com")),
    }


@pytest.fixture
def headers(app, people):
    with app.app_context():
        return {
            name: {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
            for name, user in people.items()
        }


@pytest.fixture
def trail(world, people):
    return world.add_trail(people["author"], trail_id=1)


@pytest.fixture
def client(app, world):
    return app.test_client()


def test_interaction_routes_require_login(client, trail):
    requests = [
        ("put", "/api/trails/1/rating"),
        ("post", "/api/trails/1/favorite"),
        ("delete", "/api/trails/1/favorite"),
        ("get", "/api/me/favorites"),
        ("post", "/api/trails/1/follow"),
        ("delete", "/api/trails/1/follow"),
        ("get", "/api/trails/1/comments"),
        ("post", "/api/trails/1/comments"),
        ("put", "/api/comments/1/image"),
    ]
    for method, url in requests:
        assert getattr(client, method)(url).status_code == 401, url


# ---------- ocene ----------

def test_rate_trail_and_change_rating(client, world, headers, trail):
    client.put("/api/trails/1/rating", headers=headers["pera"], json={"value": 5})
    first = client.put("/api/trails/1/rating", headers=headers["mika"], json={"value": 2})

    assert first.status_code == 200
    assert first.get_json() == {"rating": 2, "ratingAvg": 3.5, "ratingCount": 2}

    changed = client.put("/api/trails/1/rating", headers=headers["mika"], json={"value": 4})

    assert changed.get_json() == {"rating": 4, "ratingAvg": 4.5, "ratingCount": 2}  # i dalje 2 ocene
    assert world.ratings == {(2, 1): 5, (3, 1): 4}
    assert world.invalidated == 3  # posle svake ocene se brišu keširane liste


def test_author_cannot_rate_own_trail(client, world, headers, trail):
    response = client.put("/api/trails/1/rating", headers=headers["author"], json={"value": 5})

    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "own_trail"
    assert world.ratings == {} and world.invalidated == 0


@pytest.mark.parametrize("value", [0, 6, 4.5, "odlično", None])
def test_rating_must_be_whole_number_from_1_to_5(client, world, headers, trail, value):
    response = client.put("/api/trails/1/rating", headers=headers["pera"], json={"value": value})

    assert response.status_code == 422
    assert "value" in response.get_json()["error"]["details"]
    assert world.ratings == {}


def test_rate_unknown_trail_is_404(client, world, headers):
    response = client.put("/api/trails/99/rating", headers=headers["pera"], json={"value": 5})

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "trail_not_found"
    assert world.ratings == {}


# ---------- omiljene staze ----------

def test_add_and_remove_favorite(client, world, headers, trail):
    client.post("/api/trails/1/favorite", headers=headers["mika"])
    client.post("/api/trails/1/favorite", headers=headers["pera"])
    repeated = client.post("/api/trails/1/favorite", headers=headers["pera"])

    assert repeated.status_code == 200
    assert repeated.get_json() == {"favorite": True, "favoriteCount": 2}
    assert world.favorites == [(3, 1), (2, 1)]  # ponovljeno dodavanje ne pravi drugi zapis
    assert world.invalidated == 2

    removed = client.delete("/api/trails/1/favorite", headers=headers["pera"])

    assert removed.get_json() == {"favorite": False, "favoriteCount": 1}
    assert world.favorites == [(3, 1)]
    assert world.invalidated == 3
    assert client.delete("/api/trails/1/favorite", headers=headers["pera"]).status_code == 200


def test_favorite_unknown_trail_is_404(client, world, headers):
    assert client.post("/api/trails/99/favorite", headers=headers["pera"]).status_code == 404
    assert client.delete("/api/trails/99/favorite", headers=headers["pera"]).status_code == 404
    assert world.favorites == []


def test_my_favorites_returns_only_mine(client, world, people, headers, trail):
    second = world.add_trail(people["author"], trail_id=2)
    third = world.add_trail(people["author"], trail_id=3)
    world.add_favorite(2, trail.id)
    world.add_favorite(3, second.id)
    world.add_favorite(2, third.id)
    world.save_rating(3, trail.id, 4)

    body = client.get("/api/me/favorites", headers=headers["pera"]).get_json()

    assert [t["id"] for t in body["trails"]] == [3, 1]  # poslednje dodata je prva
    assert body["trails"][1]["ratingAvg"] == 4.0 and body["trails"][1]["favoriteCount"] == 1


# ---------- praćenje ----------

def test_follow_and_unfollow(client, world, headers, trail):
    first = client.post("/api/trails/1/follow", headers=headers["pera"])
    second = client.post("/api/trails/1/follow", headers=headers["pera"])

    assert first.status_code == second.status_code == 200
    assert second.get_json() == {"following": True}
    assert world.follows == [(2, 1)]  # ponovljeno praćenje ne pravi drugi zapis

    response = client.delete("/api/trails/1/follow", headers=headers["pera"])

    assert response.get_json() == {"following": False}
    assert world.follows == []
    assert client.delete("/api/trails/1/follow", headers=headers["pera"]).status_code == 200


def test_follow_unknown_trail_is_404(client, world, headers):
    response = client.post("/api/trails/99/follow", headers=headers["pera"])

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "trail_not_found"
    assert world.follows == []


# ---------- komentari ----------

def test_list_comments_newest_first(client, world, people, headers, trail):
    older = world.add_comment(people["pera"], trail, title="Prvi")
    newer = world.add_comment(people["mika"], trail, title="Drugi")

    body = client.get("/api/trails/1/comments", headers=headers["pera"]).get_json()

    assert [c["id"] for c in body["comments"]] == [newer.id, older.id]
    assert body["comments"][0]["user"]["id"] == 3 and "email" not in body["comments"][0]["user"]


def test_create_comment(client, world, headers, trail):
    response = client.post("/api/trails/1/comments", headers=headers["pera"], json=COMMENT_DATA)

    body = response.get_json()["comment"]
    assert response.status_code == 201
    assert body["title"] == "Odlična tura"  # razmaci obrisani
    assert body["user"]["id"] == 2 and body["trailId"] == 1 and body["imageId"] is None
    assert world.comments[body["id"]].user_id == 2


@pytest.mark.parametrize("field, value", [
    ("title", "   "),
    ("title", "x" * 151),
    ("text", ""),
    ("text", "x" * 2001),
])
def test_create_comment_validates_fields(client, world, headers, trail, field, value):
    response = client.post("/api/trails/1/comments", headers=headers["pera"], json={**COMMENT_DATA, field: value})

    assert response.status_code == 422
    assert field in response.get_json()["error"]["details"]
    assert world.comments == {} and world.jobs == []


def test_comment_on_unknown_trail_is_404(client, world, headers):
    response = client.post("/api/trails/99/comments", headers=headers["pera"], json=COMMENT_DATA)

    assert response.status_code == 404
    assert world.comments == {} and world.jobs == []


def test_comment_emails_trail_author(client, world, headers, trail):
    client.post("/api/trails/1/comments", headers=headers["pera"], json=COMMENT_DATA)

    job_type, email = world.jobs[0]
    assert job_type == "send_email"
    assert email["to"] == "marko@example.com"
    assert "Pančićev vrh sa Brzeća" in email["subject"]
    for text in ("Pera Perić", "Pančićev vrh sa Brzeća", "Odlična tura", COMMENT_DATA["text"]):
        assert text in email["body"]


def test_author_commenting_own_trail_gets_no_email(client, world, headers, trail):
    response = client.post("/api/trails/1/comments", headers=headers["author"], json=COMMENT_DATA)

    assert response.status_code == 201
    assert world.jobs == []


def test_comment_is_saved_even_if_queue_fails(client, world, headers, trail, monkeypatch):
    def broken_enqueue(job_type, payload):
        raise ConnectionError("Redis ne radi")

    monkeypatch.setattr(interactions_api, "enqueue", broken_enqueue)

    response = client.post("/api/trails/1/comments", headers=headers["pera"], json=COMMENT_DATA)

    assert response.status_code == 201
    assert len(world.comments) == 1


# ---------- slika komentara ----------

def put_image(client, headers, comment_id, data, name="slika.png"):
    return client.put(
        f"/api/comments/{comment_id}/image",
        headers=headers,
        data={"image": (io.BytesIO(data), name)},
        content_type="multipart/form-data",
    )


def test_comment_image_only_owner(client, world, people, headers, trail):
    comment = world.add_comment(people["pera"], trail)

    assert put_image(client, headers["mika"], comment.id, PNG).status_code == 403
    assert put_image(client, headers["pera"], comment.id, b"nije slika").status_code == 415

    response = put_image(client, headers["pera"], comment.id, PNG)

    assert response.status_code == 200
    assert response.get_json()["comment"]["imageId"] == 70
    assert world.images == [(comment.id, "image/png")]


def test_unknown_comment_image_is_404(client, headers):
    response = put_image(client, headers["pera"], 99, PNG)

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "comment_not_found"
