"""Korisnici, zahtevi i statistika (samo administrator)."""
import logging

from flask import Blueprint, jsonify, request

from ..errors import ApiError
from ..extensions import db, get_redis
from ..models import Comment, HikeLog, Image, Role, RoleRequest, RoleRequestStatus, Trail, User
from ..schemas.user import user_json
from ..services import auth as auth_service
from ..services import role_requests as role_service
from ..services.auth import current_user, role_required

bp = Blueprint("admin", __name__, url_prefix="/admin")
log = logging.getLogger(__name__)

MAX_REASON_LENGTH = 500


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def list_users() -> list[User]:
    return list(db.session.scalars(db.select(User).order_by(User.created_at.desc(), User.id.desc())))


def user_image_ids(user: User) -> set[int]:
    """Sve slike koje nestaju sa korisnikom: profil, njegove staze, komentari i prelasci,
    kao i komentari i prelasci drugih korisnika na njegovim stazama (i njih baza briše)."""
    trail_ids = db.select(Trail.id).where(Trail.author_id == user.id)
    queries = [
        db.select(Trail.image_id).where(Trail.author_id == user.id),
        db.select(Comment.image_id).where(
            db.or_(Comment.user_id == user.id, Comment.trail_id.in_(trail_ids))
        ),
        db.select(HikeLog.image_id).where(
            db.or_(HikeLog.user_id == user.id, HikeLog.trail_id.in_(trail_ids))
        ),
    ]
    ids = {user.avatar_image_id}
    for query in queries:
        ids.update(db.session.scalars(query))
    ids.discard(None)
    return ids


def delete_user(user: User) -> None:
    """Briše korisnika i sve njegove slike.

    Baza kaskadno briše staze, ocene, komentare, prelaske..., ali ne i slike
    (tabela images), pa ih ovde brišemo posebno.
    """
    image_ids = user_image_ids(user)
    db.session.delete(user)
    db.session.flush()
    if image_ids:
        db.session.execute(db.delete(Image).where(Image.id.in_(image_ids)))
    db.session.commit()
    try:
        # liste popularnih staza i top autora više ne važe
        get_redis().delete("cache:trails:popular", "cache:authors:top")
    except Exception:
        log.exception("Brisanje keša posle brisanja korisnika nije uspelo")


def load_stats() -> dict:
    count = lambda model: db.session.scalar(db.select(db.func.count()).select_from(model))  # noqa: E731
    by_role = dict(
        db.session.execute(db.select(User.role, db.func.count()).group_by(User.role)).all()
    )
    pending = db.session.scalar(
        db.select(db.func.count())
        .select_from(RoleRequest)
        .where(RoleRequest.status == RoleRequestStatus.PENDING)
    )
    return {
        "users": {
            "total": sum(by_role.values()),
            "hikers": by_role.get(Role.HIKER, 0),
            "authors": by_role.get(Role.AUTHOR, 0),
            "admins": by_role.get(Role.ADMIN, 0),
        },
        "pendingRoleRequests": pending,
        "trails": count(Trail),
        "hikes": count(HikeLog),
    }


def list_requests(status: RoleRequestStatus | None) -> list[RoleRequest]:
    query = db.select(RoleRequest).order_by(RoleRequest.created_at.desc(), RoleRequest.id.desc())
    if status is not None:
        query = query.where(RoleRequest.status == status)
    return list(db.session.scalars(query))


def load_request(request_id: int) -> RoleRequest | None:
    return db.session.get(RoleRequest, request_id)


# ---------- korisnici i statistika ----------

@bp.get("/users")
@role_required(Role.ADMIN)
def get_users():
    return jsonify(users=[user_json(user) for user in list_users()])


@bp.delete("/users/<int:user_id>")
@role_required(Role.ADMIN)
def remove_user(user_id: int):
    if user_id == current_user().id:
        raise ApiError(409, "cannot_delete_self", "Ne možete obrisati sopstveni nalog.")
    user = auth_service.load_user(user_id)
    if user is None:
        raise ApiError(404, "user_not_found", "Korisnik ne postoji.")
    delete_user(user)
    return "", 204


@bp.get("/stats")
@role_required(Role.ADMIN)
def get_stats():
    return jsonify(load_stats())


# ---------- zahtevi za ulogu autora ----------

@bp.get("/role-requests")
@role_required(Role.ADMIN)
def get_role_requests():
    """?status=PENDING (podrazumevano), APPROVED, REJECTED ili ALL."""
    value = request.args.get("status", "PENDING").upper()
    if value == "ALL":
        status = None
    else:
        try:
            status = RoleRequestStatus(value)
        except ValueError:
            raise ApiError(422, "invalid_status", "Nepoznat status zahteva.")
    return jsonify(requests=[role_service.request_json(r) for r in list_requests(status)])


def pending_request(request_id: int) -> RoleRequest:
    role_request = load_request(request_id)
    if role_request is None:
        raise ApiError(404, "request_not_found", "Zahtev ne postoji.")
    if role_request.status != RoleRequestStatus.PENDING:
        raise ApiError(409, "request_decided", "O ovom zahtevu je već odlučeno.")
    return role_request


@bp.post("/role-requests/<int:request_id>/approve")
@role_required(Role.ADMIN)
def approve_request(request_id: int):
    role_request = pending_request(request_id)
    role_service.decide(role_request, approved=True)
    return jsonify(request=role_service.request_json(role_request))


@bp.post("/role-requests/<int:request_id>/reject")
@role_required(Role.ADMIN)
def reject_request(request_id: int):
    body = request.get_json(silent=True) or {}
    reason = body.get("reason")
    reason = reason.strip() if isinstance(reason, str) else ""
    if not reason or len(reason) > MAX_REASON_LENGTH:
        raise ApiError(
            422,
            "validation_error",
            "Podaci nisu ispravni.",
            {"reason": [f"Unesite razlog odbijanja (do {MAX_REASON_LENGTH} znakova)."]},
        )

    role_request = pending_request(request_id)
    role_service.decide(role_request, approved=False, reason=reason)
    return jsonify(request=role_service.request_json(role_request))
