"""Vrednosti sa ograničenim izborom. U bazi se čuvaju kao tekst uz CHECK ograničenje."""
import enum

from ..extensions import db


class Role(enum.Enum):
    HIKER = "HIKER"
    AUTHOR = "AUTHOR"
    ADMIN = "ADMIN"


class Gender(enum.Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"


class RoleRequestStatus(enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class TrailType(enum.Enum):
    LOOP = "LOOP"          # kružna
    ONE_WAY = "ONE_WAY"    # jednosmerna
    SUMMIT = "SUMMIT"      # uspon na vrh
    RIDGE = "RIDGE"        # grebenska
    RIVER = "RIVER"        # staza uz reku
    OTHER = "OTHER"


class Difficulty(enum.Enum):
    EASY = "EASY"            # laka
    MODERATE = "MODERATE"    # srednja
    DEMANDING = "DEMANDING"  # zahtevna


class Season(enum.Enum):
    SPRING = "SPRING"
    SUMMER = "SUMMER"
    AUTUMN = "AUTUMN"
    WINTER = "WINTER"
    ALL_YEAR = "ALL_YEAR"


class StartTime(enum.Enum):
    EARLY_MORNING = "EARLY_MORNING"
    MORNING = "MORNING"
    MIDDAY = "MIDDAY"
    AFTERNOON = "AFTERNOON"
    EVENING = "EVENING"


class WeatherCondition(enum.Enum):
    SUNNY = "SUNNY"
    CLOUDY = "CLOUDY"
    RAIN = "RAIN"
    SNOW = "SNOW"
    FOG = "FOG"


class NotificationType(enum.Enum):
    NEW_HIKE = "NEW_HIKE"
    STORM = "STORM"


class ReportStatus(enum.Enum):
    PENDING = "PENDING"
    READY = "READY"
    FAILED = "FAILED"


def enum_type(enum_class: type[enum.Enum], name: str) -> db.Enum:
    return db.Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )
