"""Zahtevi za ulogu autora: obaveštenje adminima uživo i odluka sa imejlom."""
import logging
from datetime import datetime, timezone

from ..extensions import db, socketio
from ..models import Role, RoleRequest, RoleRequestStatus, User
from ..sockets import user_room
from .queue import enqueue

log = logging.getLogger(__name__)

NEW_REQUEST_EVENT = "role_request:new"


def _iso(value):
    return value.isoformat() if value else None


def request_json(role_request: RoleRequest) -> dict:
    user = role_request.user
    return {
        "id": role_request.id,
        "status": role_request.status.value if role_request.status else None,
        "rejectionReason": role_request.rejection_reason,
        "createdAt": _iso(role_request.created_at),
        "decidedAt": _iso(role_request.decided_at),
        "user": {
            "id": user.id,
            "firstName": user.first_name,
            "lastName": user.last_name,
            "email": user.email,
        },
    }


# ---------- obaveštenje adminima ----------

def admin_ids() -> list[int]:
    return list(db.session.scalars(db.select(User.id).where(User.role == Role.ADMIN)))


def notify_admins(role_request: RoleRequest) -> None:
    """Svaki admin dobija događaj u svojoj sobi "user:<id>", pa vidi zahtev bez osvežavanja."""
    payload = request_json(role_request)
    for admin_id in admin_ids():
        try:
            socketio.emit(NEW_REQUEST_EVENT, payload, to=user_room(admin_id))
        except Exception:
            log.exception("Slanje zahteva adminu %s nije uspelo", admin_id)


# ---------- odluka ----------

def commit() -> None:
    db.session.commit()


def decision_email(role_request: RoleRequest) -> dict:
    user = role_request.user
    if role_request.status == RoleRequestStatus.APPROVED:
        subject = "Zahtev za ulogu autora je odobren"
        text = "Vaš zahtev da postanete autor je odobren. Sada možete da dodajete svoje staze."
    else:
        subject = "Zahtev za ulogu autora je odbijen"
        text = (
            "Vaš zahtev da postanete autor je odbijen.\n\n"
            f"Razlog: {role_request.rejection_reason}"
        )
    body = f"Zdravo {user.first_name},\n\n{text}\n\nPlaninarske staze"
    return {"to": user.email, "subject": subject, "body": body}


def decide(role_request: RoleRequest, approved: bool, reason: str | None = None) -> None:
    """Upisuje odluku, menja ulogu ako je odobreno i šalje imejl preko worker-a."""
    role_request.status = RoleRequestStatus.APPROVED if approved else RoleRequestStatus.REJECTED
    role_request.rejection_reason = None if approved else reason
    role_request.decided_at = datetime.now(timezone.utc)
    if approved:
        role_request.user.role = Role.AUTHOR
    commit()

    # imejl šalje worker; ruta ne čeka da se pošalje
    try:
        enqueue("send_email", decision_email(role_request))
    except Exception:
        log.exception("Imejl o odluci za zahtev %s nije dodat u red", role_request.id)
