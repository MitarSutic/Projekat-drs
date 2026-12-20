"""Zapis u dnevniku prelazaka: validacija ulaza i JSON za klijenta (camelCase)."""
from datetime import date

from marshmallow import ValidationError, fields, validate

from ..models import HikeLog, User, WeatherCondition
from .auth import REQUIRED, BaseSchema

MAX_DURATION_MINUTES = 7 * 24 * 60  # 7 dana
MAX_DISTANCE_KM = 1000


def validate_hike_date(value: date) -> None:
    if value > date.today() or value.year < 1950:
        raise ValidationError("Datum prelaska mora biti između 1950. godine i danas.")


class HikeSchema(BaseSchema):
    """Isti podaci za dodavanje i izmenu zapisa. Trajanje se šalje u minutima."""

    hiked_on = fields.Date(
        required=True,
        data_key="hikedOn",
        validate=validate_hike_date,
        error_messages={**REQUIRED, "invalid": "Datum nije ispravan (očekuje se GGGG-MM-DD)."},
    )
    duration_minutes = fields.Integer(
        required=True,
        strict=True,
        data_key="durationMinutes",
        validate=validate.Range(
            min=1,
            max=MAX_DURATION_MINUTES,
            error="Trajanje mora biti od 1 minuta do 7 dana.",
        ),
        error_messages={**REQUIRED, "invalid": "Unesite trajanje u celim minutima."},
    )
    distance_km = fields.Float(
        required=True,
        data_key="distanceKm",
        validate=validate.Range(
            min=0,
            min_inclusive=False,
            max=MAX_DISTANCE_KM,
            error=f"Distanca mora biti veća od 0 i najviše {MAX_DISTANCE_KM} km.",
        ),
        error_messages={**REQUIRED, "invalid": "Unesite broj kilometara."},
    )
    weather = fields.Enum(
        WeatherCondition,
        by_value=True,
        required=True,
        error_messages={**REQUIRED, "unknown": "Izaberite jednu od ponuđenih vrednosti."},
    )


def _iso(value):
    return value.isoformat() if value else None


def person_json(user: User | None) -> dict | None:
    """Javni podaci o korisniku uz zapis (bez imejla i adrese)."""
    if user is None:
        return None
    return {
        "id": user.id,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "avatarImageId": user.avatar_image_id,
    }


def hike_json(hike: HikeLog) -> dict:
    trail = hike.trail
    return {
        "id": hike.id,
        "trailId": hike.trail_id,
        "hikedOn": _iso(hike.hiked_on),
        "durationMinutes": hike.duration_minutes,
        "distanceKm": hike.distance_km,
        "weather": hike.weather.value if hike.weather else None,
        "imageId": hike.image_id,
        "createdAt": _iso(hike.created_at),
        "user": person_json(hike.user),
        "trail": {"id": trail.id, "name": trail.name, "massif": trail.massif} if trail else None,
    }
