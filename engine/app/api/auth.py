"""Registracija, prijava i odjava."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, jwt_required
from sqlalchemy.exc import IntegrityError

from ..errors import ApiError
from ..extensions import db
from ..models import Role, User
from ..schemas.auth import LoginSchema, RegisterSchema
from ..schemas.user import user_json
from ..services import auth as auth_service

bp = Blueprint("auth", __name__, url_prefix="/auth")


def email_taken() -> ApiError:
    return ApiError(409, "email_taken", "Nalog sa ovim email-om već postoji.")


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def find_user_by_email(email: str) -> User | None:
    return db.session.scalar(db.select(User).filter_by(email=email))


def save_user(user: User) -> None:
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        # dva istovremena zahteva sa istim email-om: baza propušta samo jedan
        db.session.rollback()
        raise email_taken()


def session_response(user: User, status: int = 200):
    """Isti oblik odgovora posle registracije i prijave: {token, user}."""
    token = create_access_token(identity=str(user.id))
    return jsonify(token=token, user=user_json(user)), status


def locked_error(seconds: int) -> ApiError:
    minutes = max((seconds + 59) // 60, 1)
    return ApiError(
        429,
        "account_locked",
        f"Previše neuspešnih pokušaja. Pokušajte ponovo za {minutes} min.",
        {"retryAfter": seconds},
    )


# ---------- rute ----------

@bp.post("/register")
def register():
    data = RegisterSchema().load(request.get_json(silent=True) or {})
    if find_user_by_email(data["email"]) is not None:
        raise email_taken()

    password = data.pop("password")
    user = User(**data, role=Role.HIKER)  # nov nalog je uvek planinar
    user.set_password(password)
    save_user(user)
    return session_response(user, 201)


@bp.post("/login")
def login():
    data = LoginSchema().load(request.get_json(silent=True) or {})
    email = data["email"]

    seconds = auth_service.lock_seconds_left(email)
    if seconds:
        raise locked_error(seconds)

    user = find_user_by_email(email)
    if user is None or not user.check_password(data["password"]):
        # ista poruka za nepostojeći email i pogrešnu lozinku
        attempts_left = auth_service.register_failure(email)
        if attempts_left == 0:
            raise locked_error(auth_service.LOCK_SECONDS)
        raise ApiError(
            401,
            "invalid_credentials",
            "Pogrešan email ili lozinka.",
            {"attemptsLeft": attempts_left},
        )

    auth_service.clear_failures(email)
    return session_response(user)


@bp.post("/logout")
@jwt_required()
def logout():
    token = get_jwt()
    auth_service.revoke_token(token["jti"], token["exp"])
    return "", 204
