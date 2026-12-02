from datetime import date, datetime

from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from .enums import Gender, Role, RoleRequestStatus, enum_type
from .mixins import CreatedAtMixin


class User(CreatedAtMixin, db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(db.String(50))
    last_name: Mapped[str] = mapped_column(db.String(50))
    email: Mapped[str] = mapped_column(db.String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(db.String(255))
    birth_date: Mapped[date]
    gender: Mapped[Gender] = mapped_column(enum_type(Gender, "gender"))
    country: Mapped[str] = mapped_column(db.String(80))
    street: Mapped[str] = mapped_column(db.String(120))
    street_number: Mapped[str] = mapped_column(db.String(20))
    role: Mapped[Role] = mapped_column(
        enum_type(Role, "role"), default=Role.HIKER, server_default=Role.HIKER.value
    )
    avatar_image_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("images.id", ondelete="SET NULL")
    )

    avatar: Mapped["Image | None"] = relationship()
    trails: Mapped[list["Trail"]] = relationship(
        back_populates="author", cascade="all, delete-orphan", passive_deletes=True
    )
    role_requests: Mapped[list["RoleRequest"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    @validates("email")
    def _normalize_email(self, key, value: str) -> str:
        return value.strip().lower()

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class RoleRequest(CreatedAtMixin, db.Model):
    """Zahtev planinara da postane autor."""

    __tablename__ = "role_requests"
    __table_args__ = (
        db.CheckConstraint(
            "status <> 'REJECTED' OR rejection_reason IS NOT NULL",
            name="rejection_has_reason",
        ),
        # najviše jedan zahtev na čekanju po korisniku
        db.Index(
            "uq_role_requests_pending_user",
            "user_id",
            unique=True,
            postgresql_where=db.text("status = 'PENDING'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        db.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[RoleRequestStatus] = mapped_column(
        enum_type(RoleRequestStatus, "status"),
        default=RoleRequestStatus.PENDING,
        server_default=RoleRequestStatus.PENDING.value,
    )
    rejection_reason: Mapped[str | None] = mapped_column(db.Text)
    decided_at: Mapped[datetime | None] = mapped_column(db.DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="role_requests")
