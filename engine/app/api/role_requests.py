"""Zahtev za ulogu autora."""
from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError

from ..errors import ApiError
from ..extensions import db
from ..models import Role, RoleRequest, RoleRequestStatus
from ..services import role_requests as role_service
from ..services.auth import current_user, role_required

bp = Blueprint("role_requests", __name__, url_prefix="/role-requests")


def already_pending() -> ApiError:
    return ApiError(409, "request_pending", "Već imate zahtev koji čeka odluku.")


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def find_pending(user_id: int) -> RoleRequest | None:
    return db.session.scalar(
        db.select(RoleRequest).filter_by(user_id=user_id, status=RoleRequestStatus.PENDING)
    )


def find_latest(user_id: int) -> RoleRequest | None:
    return db.session.scalar(
        db.select(RoleRequest)
        .filter_by(user_id=user_id)
        .order_by(RoleRequest.created_at.desc(), RoleRequest.id.desc())
        .limit(1)
    )


def save_request(role_request: RoleRequest) -> None:
    db.session.add(role_request)
    try:
        db.session.commit()
    except IntegrityError:
        # baza dozvoljava samo jedan zahtev na čekanju po korisniku
        db.session.rollback()
        raise already_pending()


# ---------- rute ----------

@bp.post("")
@role_required(Role.HIKER)  # autor i admin ne šalju zahtev
def create_request():
    user = current_user()
    if find_pending(user.id) is not None:
        raise already_pending()

    role_request = RoleRequest(user=user, status=RoleRequestStatus.PENDING)
    save_request(role_request)
    role_service.notify_admins(role_request)
    return jsonify(request=role_service.request_json(role_request)), 201


@bp.get("/me")
@role_required()
def my_latest_request():
    """Poslednji zahtev prijavljenog korisnika (ili null), za prikaz na profilu."""
    role_request = find_latest(current_user().id)
    return jsonify(request=role_service.request_json(role_request) if role_request else None)
