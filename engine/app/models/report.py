from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .enums import ReportStatus, enum_type
from .mixins import CreatedAtMixin


class Report(CreatedAtMixin, db.Model):
    """PDF izveštaj koji pravi worker."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    requested_by: Mapped[int] = mapped_column(
        db.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[ReportStatus] = mapped_column(
        enum_type(ReportStatus, "status"),
        default=ReportStatus.PENDING,
        server_default=ReportStatus.PENDING.value,
    )
    content: Mapped[bytes | None] = mapped_column(db.LargeBinary, deferred=True)
