"""Kako se korisnik šalje klijentu (camelCase, bez lozinke)."""
from ..models import User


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
