"""Ocena staze: ceo broj od 1 do 5."""
from marshmallow import fields, validate

from .auth import REQUIRED, BaseSchema

MIN_RATING = 1
MAX_RATING = 5


class RatingSchema(BaseSchema):
    value = fields.Integer(
        required=True,
        strict=True,  # 4.5 nije ocena, pa se ne zaokružuje
        validate=validate.Range(
            min=MIN_RATING,
            max=MAX_RATING,
            error=f"Ocena mora biti od {MIN_RATING} do {MAX_RATING}.",
        ),
        error_messages={**REQUIRED, "invalid": "Ocena mora biti ceo broj."},
    )
