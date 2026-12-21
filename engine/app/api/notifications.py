"""Obaveštenja korisnika: lista i označavanje kao pročitano.

Nova obaveštenja stižu i uživo (`hike:new`, `storm:alert`); ovde se čitaju iz baze.
"""
from flask import Blueprint, jsonify

from ..errors import ApiError
from ..extensions import db
from ..models import Notification
from ..services.auth import current_user, role_required
from ..services.notifications import notification_json

bp = Blueprint("notifications", __name__, url_prefix="/notifications")

MAX_NOTIFICATIONS = 100


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def list_notifications(user_id: int) -> list[Notification]:
    return list(db.session.scalars(
        db.select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(MAX_NOTIFICATIONS)
    ))


def count_unread(user_id: int) -> int:
    return db.session.scalar(
        db.select(db.func.count())
        .select_from(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
    )


def load_notification(notification_id: int) -> Notification | None:
    return db.session.get(Notification, notification_id)


def mark_read(notification: Notification) -> None:
    notification.is_read = True
    db.session.commit()


# ---------- rute ----------

@bp.get("")
@role_required()
def my_notifications():
    """Najnovija obaveštenja i ukupan broj nepročitanih."""
    user = current_user()
    return jsonify(
        notifications=[notification_json(n) for n in list_notifications(user.id)],
        unreadCount=count_unread(user.id),
    )


@bp.patch("/<int:notification_id>/read")
@role_required()
def read_notification(notification_id: int):
    user = current_user()
    notification = load_notification(notification_id)
    # za tuđe obaveštenje isti odgovor kao za nepostojeće, da se ne otkriva da postoji
    if notification is None or notification.user_id != user.id:
        raise ApiError(404, "notification_not_found", "Obaveštenje ne postoji.")
    mark_read(notification)
    return jsonify(notification=notification_json(notification), unreadCount=count_unread(user.id))
