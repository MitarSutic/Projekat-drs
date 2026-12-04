"""Validacija podataka za registraciju i prijavu.

Nazivi polja u JSON-u su camelCase (firstName...), kao u client/src/types/index.ts.
"""
from datetime import date

from marshmallow import EXCLUDE, Schema, ValidationError, fields, pre_load, validate

from ..models import Gender

REQUIRED = {"required": "Obavezno polje.", "null": "Obavezno polje."}


def text_field(data_key: str, max_length: int) -> fields.String:
    return fields.String(
        required=True,
        data_key=data_key,
        error_messages=REQUIRED,
        validate=validate.Length(
            min=1, max=max_length, error=f"Unesite od 1 do {max_length} znakova."
        ),
    )


def validate_birth_date(value: date) -> None:
    if value >= date.today() or value.year < 1900:
        raise ValidationError("Datum rođenja nije ispravan.")


class BaseSchema(Schema):
    class Meta:
        unknown = EXCLUDE  # višak polja (npr. potvrda lozinke) se ignoriše

    @pre_load
    def clean(self, data, **kwargs):
        """Briše razmake oko teksta (osim lozinke) i prebacuje email u mala slova."""
        if not isinstance(data, dict):
            return data
        cleaned = {
            key: value.strip() if isinstance(value, str) and "password" not in key.lower() else value
            for key, value in data.items()
        }
        if isinstance(cleaned.get("email"), str):
            cleaned["email"] = cleaned["email"].lower()
        return cleaned


def password_field(data_key: str = "password", required: bool = True) -> fields.String:
    return fields.String(
        required=required,
        load_only=True,
        data_key=data_key,
        error_messages=REQUIRED,
        validate=validate.Length(min=8, max=128, error="Lozinka mora imati od 8 do 128 znakova."),
    )


class UserDataSchema(BaseSchema):
    """Lični podaci korisnika: isti su pri registraciji i izmeni profila."""

    first_name = text_field("firstName", 50)
    last_name = text_field("lastName", 50)
    email = fields.Email(
        required=True,
        validate=validate.Length(max=255),
        error_messages={**REQUIRED, "invalid": "Email nije ispravan."},
    )
    birth_date = fields.Date(
        required=True,
        data_key="birthDate",
        validate=validate_birth_date,
        error_messages={**REQUIRED, "invalid": "Datum nije ispravan (očekuje se GGGG-MM-DD)."},
    )
    gender = fields.Enum(
        Gender,
        by_value=True,
        required=True,
        error_messages={**REQUIRED, "unknown": "Izaberite jednu od ponuđenih vrednosti."},
    )
    country = text_field("country", 80)
    street = text_field("street", 120)
    street_number = text_field("streetNumber", 20)


class RegisterSchema(UserDataSchema):
    password = password_field()


class LoginSchema(BaseSchema):
    email = fields.String(
        required=True,
        error_messages=REQUIRED,
        validate=validate.Length(min=1, max=255, error="Email može imati najviše 255 znakova."),
    )
    password = fields.String(
        required=True,
        error_messages=REQUIRED,
        validate=validate.Length(min=1, max=255, error="Lozinka može imati najviše 255 znakova."),
    )
