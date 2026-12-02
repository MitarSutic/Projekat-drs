"""Ocene, omiljene staze, praćenje i komentari."""
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .mixins import CreatedAtMixin


class _UserTrailLink(CreatedAtMixin):
    """Veza korisnik-staza; par je primarni ključ, pa nema duplikata."""

    user_id: Mapped[int] = mapped_column(
        db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    trail_id: Mapped[int] = mapped_column(
        db.ForeignKey("trails.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class Rating(_UserTrailLink, db.Model):
    __tablename__ = "ratings"
    __table_args__ = (db.CheckConstraint("value BETWEEN 1 AND 5", name="value_range"),)

    value: Mapped[int] = mapped_column(db.SmallInteger)


class Favorite(_UserTrailLink, db.Model):
    __tablename__ = "favorites"


class Follow(_UserTrailLink, db.Model):
    __tablename__ = "follows"


class Comment(CreatedAtMixin, db.Model):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        db.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    trail_id: Mapped[int] = mapped_column(
        db.ForeignKey("trails.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(db.String(150))
    text: Mapped[str] = mapped_column(db.Text)
    image_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("images.id", ondelete="SET NULL")
    )

    user: Mapped["User"] = relationship()
    trail: Mapped["Trail"] = relationship()
    image: Mapped["Image | None"] = relationship()
