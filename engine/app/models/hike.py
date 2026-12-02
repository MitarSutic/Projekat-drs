from datetime import date

from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .enums import WeatherCondition, enum_type
from .mixins import CreatedAtMixin


class HikeLog(CreatedAtMixin, db.Model):
    """Zapis u dnevniku prelazaka."""

    __tablename__ = "hike_logs"
    __table_args__ = (
        db.CheckConstraint("duration_minutes > 0", name="duration_positive"),
        db.CheckConstraint("distance_km > 0", name="distance_positive"),
        db.Index("ix_hike_logs_trail_duration", "trail_id", "duration_minutes"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        db.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    trail_id: Mapped[int] = mapped_column(db.ForeignKey("trails.id", ondelete="CASCADE"))
    hiked_on: Mapped[date]
    duration_minutes: Mapped[int]
    distance_km: Mapped[float]
    weather: Mapped[WeatherCondition] = mapped_column(enum_type(WeatherCondition, "weather"))
    image_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("images.id", ondelete="SET NULL")
    )

    user: Mapped["User"] = relationship()
    trail: Mapped["Trail"] = relationship()
    image: Mapped["Image | None"] = relationship()
