"""Profil korisnika: kako se šalje klijentu (camelCase, bez lozinke) i šta sme da se menja."""
from marshmallow import fields

from ..models import User
from .auth import REQUIRED, UserDataSchema, password_field


class ProfileSchema(UserDataSchema):
    """Izmena profila. Lozinka se menja samo ako je poslata nova, uz trenutnu lozinku."""

    current_password = fields.String(
        load_only=True, data_key="currentPassword", error_messages=REQUIRED
    )
    new_password = password_field("newPassword", required=False)


def _iso(value):
    return value.isoformat() if value else None


def _value(enum_member):
    return enum_member.value if enum_member else None


def user_json(user: User) -> dict:
    return {
        "id": user.id,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "email": user.email,
        "role": _value(user.role),
        "birthDate": _iso(user.birth_date),
        "gender": _value(user.gender),
        "country": user.country,
        "street": user.street,
        "streetNumber": user.street_number,
        "avatarImageId": user.avatar_image_id,
        "createdAt": _iso(user.created_at),
    }
