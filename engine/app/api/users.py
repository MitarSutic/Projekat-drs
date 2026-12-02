"""Korisnički profil i slika profila."""
from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from ..errors import ApiError
from ..extensions import db
from ..models import Image, User
from ..schemas.user import ProfileSchema, user_json
from ..services.auth import current_user, role_required
from ..services.images import read_image_upload
from . import auth as auth_api

bp = Blueprint("users", __name__, url_prefix="/users")


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def save_changes() -> None:
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise auth_api.email_taken()


def replace_avatar(user: User, content_type: str, data: bytes) -> None:
    """Postavlja novu sliku profila i briše staru (baza je sama ne briše)."""
    old = user.avatar
    user.avatar = Image(content_type=content_type, data=data)
    if old is not None:
        db.session.delete(old)
    db.session.commit()


# ---------- rute ----------

@bp.get("/me")
@role_required()
def get_me():
    return jsonify(user=user_json(current_user()))


@bp.put("/me")
@role_required()
def update_me():
    user = current_user()
    data = ProfileSchema().load(request.get_json(silent=True) or {})

    if data["email"] != user.email and auth_api.find_user_by_email(data["email"]) is not None:
        raise auth_api.email_taken()

    current_password = data.pop("current_password", None)
    new_password = data.pop("new_password", None)
    if new_password:
        if not current_password or not user.check_password(current_password):
            raise ApiError(
                422,
                "validation_error",
                "Podaci nisu ispravni.",
                {"currentPassword": ["Trenutna lozinka nije tačna."]},
            )
        user.set_password(new_password)

    for field, value in data.items():
        setattr(user, field, value)  # uloga se ovde ne menja
    save_changes()
    return jsonify(user=user_json(user))


@bp.put("/me/avatar")
@role_required()
def upload_avatar():
    user = current_user()
    content_type, data = read_image_upload(request.files.get("avatar"))
    replace_avatar(user, content_type, data)
    return jsonify(user=user_json(user))
