"""Obaveštenja korisnika: JSON za klijenta i poruka pratiocima o novom prelasku.

Upozorenja o nevremenu (`storm:alert`) pravi services/storm.py; ovde su samo novi prelasci.
"""
import logging

from ..extensions import db, socketio
from ..models import Follow, HikeLog, Notification, NotificationType
from ..sockets import user_room

log = logging.getLogger(__name__)

NEW_HIKE_EVENT = "hike:new"


def notification_json(notification: Notification) -> dict:
    return {
        "id": notification.id,
        "type": notification.type.value,
        "message": notification.message,
        "trailId": notification.trail_id,
        "isRead": bool(notification.is_read),
        "createdAt": notification.created_at.isoformat() if notification.created_at else None,
    }


def hike_message(hike: HikeLog) -> str:
    day = hike.hiked_on
    return (
        f"{hike.user.first_name} {hike.user.last_name}: prelazak staze „{hike.trail.name}“, "
        f"{day.day}. {day.month}. {day.year}."
    )


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def follower_ids(trail_id: int) -> list[int]:
    return list(db.session.scalars(db.select(Follow.user_id).where(Follow.trail_id == trail_id)))


def save_notifications(user_ids: list[int], trail_id: int, message: str) -> list[tuple[int, dict]]:
    """Upisuje obaveštenje svakom korisniku. Vraća parove (id korisnika, obaveštenje za klijenta)."""
    notifications = [
        Notification(
            user_id=user_id, trail_id=trail_id, type=NotificationType.NEW_HIKE, message=message
        )
        for user_id in user_ids
    ]
    db.session.add_all(notifications)
    db.session.flush()  # baza dodeljuje id i vreme, pa se JSON pravi bez ponovnog čitanja
    created = [(n.user_id, notification_json(n)) for n in notifications]
    db.session.commit()
    return created


# ---------- slanje ----------

def notify_followers(hike: HikeLog) -> None:
    """Pratioci staze dobijaju zapis u bazi i događaj uživo u svojoj sobi "user:<id>".

    Onaj ko je zabeležio prelazak ne dobija obaveštenje o sebi.
    """
    user_ids = [user_id for user_id in follower_ids(hike.trail_id) if user_id != hike.user_id]
    if not user_ids:
        return
    for user_id, payload in save_notifications(user_ids, hike.trail_id, hike_message(hike)):
        try:
            socketio.emit(NEW_HIKE_EVENT, payload, to=user_room(user_id))
        except Exception:
            # obaveštenje je već u bazi, pa ga korisnik vidi kad otvori listu
            log.exception("Slanje uživo nije uspelo (korisnik %s)", user_id)
