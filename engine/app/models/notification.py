from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .enums import NotificationType, enum_type
from .mixins import CreatedAtMixin


class Notification(CreatedAtMixin, db.Model):
    __tablename__ = "notifications"
    __table_args__ = (db.Index("ix_notifications_user_read", "user_id", "is_read"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(db.ForeignKey("users.id", ondelete="CASCADE"))
    trail_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("trails.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[NotificationType] = mapped_column(enum_type(NotificationType, "type"))
    message: Mapped[str] = mapped_column(db.Text)
    is_read: Mapped[bool] = mapped_column(default=False, server_default=db.false())
