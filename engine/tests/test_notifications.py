"""Lista obaveštenja, čitanje i obaveštavanje pratilaca o novom prelasku (baza i Socket.IO su zamenjeni)."""
import itertools
from datetime import date, datetime, timedelta, timezone

import pytest
from flask_jwt_extended import create_access_token

from app import create_app
from app.api import notifications as notifications_api
from app.models import HikeLog, Notification, NotificationType, Trail, WeatherCondition
from app.services import auth as auth_service
from app.services import notifications as notification_service

from .test_auth import FakeUsers, make_user
from .test_health import TEST_CONFIG


class World:
    """Korisnici, pratioci, obaveštenja i događaji poslati uživo, u memoriji."""

    def __init__(self):
        self.users = FakeUsers()
        self.followers = {}      # id staze -> id-jevi pratilaca
        self.notifications = {}
        self.emitted = []        # (događaj, podaci, soba)
        self.ids = itertools.count(1)

    def add(self, user_id, message="Poruka", is_read=False, kind=NotificationType.NEW_HIKE, trail_id=1):
        notification = Notification(
            id=next(self.ids), user_id=user_id, trail_id=trail_id, type=kind, message=message, is_read=is_read,
        )
        notification.created_at = datetime(2026, 12, 1, tzinfo=timezone.utc) + timedelta(minutes=notification.id)
        self.notifications[notification.id] = notification
        return notification

    def list_notifications(self, user_id):
        mine = [n for n in self.notifications.values() if n.user_id == user_id]
        return sorted(mine, key=lambda n: n.id, reverse=True)

    def count_unread(self, user_id):
        return sum(1 for n in self.notifications.values() if n.user_id == user_id and not n.is_read)

    def mark_read(self, notification):
        notification.is_read = True

    def save_notifications(self, user_ids, trail_id, message):
        rows = [self.add(user_id, message, trail_id=trail_id) for user_id in user_ids]
        return [(n.user_id, notification_service.notification_json(n)) for n in rows]

    def emit(self, event, payload, to=None):
        self.emitted.append((event, payload, to))


@pytest.fixture
def app():
    return create_app(TEST_CONFIG)


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setattr(auth_service, "load_user", w.users.by_id.get)
    monkeypatch.setattr(notifications_api, "list_notifications", w.list_notifications)
    monkeypatch.setattr(notifications_api, "count_unread", w.count_unread)
    monkeypatch.setattr(notifications_api, "load_notification", w.notifications.get)
    monkeypatch.setattr(notifications_api, "mark_read", w.mark_read)
    monkeypatch.setattr(notification_service, "follower_ids", lambda trail_id: w.followers.get(trail_id, []))
    monkeypatch.setattr(notification_service, "save_notifications", w.save_notifications)
    monkeypatch.setattr(notification_service.socketio, "emit", w.emit)
    return w


@pytest.fixture
def people(world):
    ana = make_user(user_id=1, email="ana@example.com")
    ana.first_name, ana.last_name = "Ana", "Nikolić"
    return {
        "ana": world.users.add(ana),
        "petar": world.users.add(make_user(user_id=2, email="petar@example.com")),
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


@pytest.fixture
def hike(people):
    """Petar je prešao stazu 1."""
    trail = Trail(id=1, name="Midžor sa Dojkinaca", massif="Stara planina", length_km=19.0)
    petar = people["petar"]
    return HikeLog(
        id=7, user_id=petar.id, user=petar, trail_id=trail.id, trail=trail, hiked_on=date(2026, 10, 4),
        duration_minutes=480, distance_km=19.0, weather=WeatherCondition.SUNNY,
    )


# ---------- rute ----------

def test_notification_routes_require_login(client):
    assert client.get("/api/notifications").status_code == 401
    assert client.patch("/api/notifications/1/read").status_code == 401


def test_list_returns_only_mine_with_unread_count(client, world, headers):
    older = world.add(1, "Prva", is_read=True)
    newer = world.add(1, "Druga", kind=NotificationType.STORM)
    world.add(2, "Tuđa")

    body = client.get("/api/notifications", headers=headers["ana"]).get_json()

    assert [n["id"] for n in body["notifications"]] == [newer.id, older.id]
    assert body["unreadCount"] == 1
    assert body["notifications"][0] == {
        "id": newer.id, "type": "STORM", "message": "Druga", "trailId": 1, "isRead": False,
        "createdAt": newer.created_at.isoformat(),
    }


def test_mark_as_read(client, world, headers):
    first = world.add(1)
    world.add(1)

    response = client.patch(f"/api/notifications/{first.id}/read", headers=headers["ana"])
    repeated = client.patch(f"/api/notifications/{first.id}/read", headers=headers["ana"])

    assert response.status_code == repeated.status_code == 200
    body = repeated.get_json()
    assert body["notification"]["isRead"] is True and body["unreadCount"] == 1


def test_other_users_notification_is_404(client, world, headers):
    foreign = world.add(2)

    for notification_id in (foreign.id, 99):
        response = client.patch(f"/api/notifications/{notification_id}/read", headers=headers["ana"])
        assert response.status_code == 404
        assert response.get_json()["error"]["code"] == "notification_not_found"
    assert foreign.is_read is False


# ---------- nov prelazak ----------

def test_new_hike_notifies_followers_but_not_the_hiker(world, hike):
    world.followers[1] = [1, 2, 3]  # Petar (2) prati stazu koju je prešao

    notification_service.notify_followers(hike)

    assert [(event, room) for event, _, room in world.emitted] == [
        ("hike:new", "user:1"), ("hike:new", "user:3"),
    ]
    saved = world.list_notifications(1)[0]
    payload = world.emitted[0][1]
    assert payload["id"] == saved.id and payload["trailId"] == 1 and payload["isRead"] is False
    assert payload["type"] == "NEW_HIKE"
    for text in ("Midžor sa Dojkinaca", "Pera Perić", "4. 10. 2026."):
        assert text in payload["message"]
    assert world.list_notifications(2) == []


def test_new_hike_without_followers_sends_nothing(world, hike):
    world.followers[1] = [2]  # jedini pratilac je onaj ko je zabeležio prelazak

    notification_service.notify_followers(hike)

    assert world.notifications == {} and world.emitted == []


def test_emit_failure_does_not_stop_other_followers(world, hike, monkeypatch):
    world.followers[1] = [1, 3]

    def flaky_emit(event, payload, to=None):
        if to == "user:1":
            raise ConnectionError("Redis ne radi")
        world.emit(event, payload, to)

    monkeypatch.setattr(notification_service.socketio, "emit", flaky_emit)

    notification_service.notify_followers(hike)

    assert [room for _, _, room in world.emitted] == ["user:3"]
    assert len(world.notifications) == 2  # oba obaveštenja su u bazi
