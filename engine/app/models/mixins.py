from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        db.DateTime(timezone=True), server_default=db.func.now()
    )
