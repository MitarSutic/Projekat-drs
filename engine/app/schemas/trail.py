"""Validacija podataka staze. Nazivi polja su camelCase, kao u client/src/types/index.ts."""
from marshmallow import fields, pre_load, validate

from ..models import Difficulty, Season, StartTime, TrailType
from .auth import REQUIRED, BaseSchema, text_field

MAX_STEPS = 30
MAX_STEP_LENGTH = 1000


def enum_field(enum_class, data_key: str) -> fields.Enum:
    return fields.Enum(
        enum_class,
        by_value=True,
        required=True,
        data_key=data_key,
        error_messages={**REQUIRED, "unknown": "Izaberite jednu od ponuđenih vrednosti."},
    )


def number_field(field_class, data_key: str, low, high, error: str):
    return field_class(
        required=True,
        data_key=data_key,
        validate=validate.Range(min=low, max=high, error=error),
        error_messages={**REQUIRED, "invalid": "Unesite broj."},
    )


def flag_field(data_key: str) -> fields.Boolean:
    return fields.Boolean(
        load_default=False, data_key=data_key, error_messages={"invalid": "Očekuje se da/ne."}
    )


def step_field() -> fields.String:
    return fields.String(
        validate=validate.Length(
            min=1, max=MAX_STEP_LENGTH, error=f"Opis deonice ima od 1 do {MAX_STEP_LENGTH} znakova."
        ),
        error_messages={"invalid": "Opis deonice mora biti tekst."},
    )


class TrailSchema(BaseSchema):
    """Dodavanje i izmena staze (izmena šalje sva polja, kao i dodavanje)."""

    name = text_field("name", 200)
    massif = text_field("massif", 100)
    trail_type = enum_field(TrailType, "trailType")
    length_km = number_field(
        fields.Float, "lengthKm", 0.1, 500, "Dužina mora biti između 0,1 i 500 km."
    )
    ascent_m = number_field(
        fields.Integer, "ascentM", 0, 10000, "Uspon mora biti između 0 i 10000 m."
    )
    highest_point_m = number_field(
        fields.Integer, "highestPointM", 0, 9000, "Najviša tačka mora biti između 0 i 9000 m."
    )
    summit_lat = number_field(
        fields.Float, "summitLat", -90, 90, "Geografska širina mora biti između -90 i 90."
    )
    summit_lon = number_field(
        fields.Float, "summitLon", -180, 180, "Geografska dužina mora biti između -180 i 180."
    )
    season = enum_field(Season, "season")
    start_time = enum_field(StartTime, "startTime")
    duration_minutes = number_field(
        fields.Integer, "durationMinutes", 1, 10000, "Trajanje mora biti između 1 i 10000 minuta."
    )
    difficulty = enum_field(Difficulty, "difficulty")
    group_size = number_field(
        fields.Integer, "groupSize", 1, 100, "Veličina grupe mora biti između 1 i 100."
    )
    equipment = text_field("equipment", 2000)
    steps = fields.List(
        step_field(),
        required=True,
        validate=validate.Length(
            min=1, max=MAX_STEPS, error=f"Unesite od 1 do {MAX_STEPS} deonica."
        ),
        error_messages={**REQUIRED, "invalid": "Deonice moraju biti lista."},
    )
    is_marked = flag_field("isMarked")
    has_water = flag_field("hasWater")
    has_lodge = flag_field("hasLodge")
    kid_friendly = flag_field("kidFriendly")
    pets_allowed = flag_field("petsAllowed")

    @pre_load
    def strip_steps(self, data, **kwargs):
        """Briše razmake i oko opisa deonica (BaseSchema to radi samo za polja prvog nivoa)."""
        if isinstance(data, dict) and isinstance(data.get("steps"), list):
            data = {
                **data,
                "steps": [s.strip() if isinstance(s, str) else s for s in data["steps"]],
            }
        return data
