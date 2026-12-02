from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .enums import Difficulty, Season, StartTime, TrailType, enum_type
from .mixins import CreatedAtMixin


class Trail(CreatedAtMixin, db.Model):
    __tablename__ = "trails"
    __table_args__ = (
        db.CheckConstraint("length_km > 0", name="length_positive"),
        db.CheckConstraint("ascent_m >= 0", name="ascent_not_negative"),
        db.CheckConstraint("highest_point_m BETWEEN 0 AND 9000", name="highest_point_range"),
        db.CheckConstraint("summit_lat BETWEEN -90 AND 90", name="latitude_range"),
        db.CheckConstraint("summit_lon BETWEEN -180 AND 180", name="longitude_range"),
        db.CheckConstraint("duration_minutes > 0", name="duration_positive"),
        db.CheckConstraint("group_size > 0", name="group_size_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(
        db.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(db.String(200))
    massif: Mapped[str] = mapped_column(db.String(100), index=True)
    trail_type: Mapped[TrailType] = mapped_column(enum_type(TrailType, "trail_type"))
    length_km: Mapped[float]
    ascent_m: Mapped[int]
    highest_point_m: Mapped[int]
    summit_lat: Mapped[float] = mapped_column(db.Double)
    summit_lon: Mapped[float] = mapped_column(db.Double)
    season: Mapped[Season] = mapped_column(enum_type(Season, "season"))
    start_time: Mapped[StartTime] = mapped_column(enum_type(StartTime, "start_time"))
    duration_minutes: Mapped[int]
    difficulty: Mapped[Difficulty] = mapped_column(enum_type(Difficulty, "difficulty"))
    group_size: Mapped[int]
    equipment: Mapped[str] = mapped_column(db.Text)
    image_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("images.id", ondelete="SET NULL")
    )
    is_marked: Mapped[bool] = mapped_column(default=False, server_default=db.false())
    has_water: Mapped[bool] = mapped_column(default=False, server_default=db.false())
    has_lodge: Mapped[bool] = mapped_column(default=False, server_default=db.false())
    kid_friendly: Mapped[bool] = mapped_column(default=False, server_default=db.false())
    pets_allowed: Mapped[bool] = mapped_column(default=False, server_default=db.false())
    updated_at: Mapped[datetime] = mapped_column(
        db.DateTime(timezone=True), server_default=db.func.now(), onupdate=db.func.now()
    )

    author: Mapped["User"] = relationship(back_populates="trails")
    image: Mapped["Image | None"] = relationship()
    steps: Mapped[list["TrailStep"]] = relationship(
        back_populates="trail",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TrailStep.position",
    )


class TrailStep(db.Model):
    """Jedna deonica u opisu rute."""

    __tablename__ = "trail_steps"
    __table_args__ = (
        # provera tek na kraju transakcije, da se koraci mogu zameniti u jednom koraku
        db.UniqueConstraint("trail_id", "position", deferrable=True, initially="DEFERRED"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    trail_id: Mapped[int] = mapped_column(db.ForeignKey("trails.id", ondelete="CASCADE"))
    position: Mapped[int]
    description: Mapped[str] = mapped_column(db.Text)

    trail: Mapped[Trail] = relationship(back_populates="steps")
