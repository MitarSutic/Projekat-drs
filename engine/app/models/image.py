from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .mixins import CreatedAtMixin


class Image(CreatedAtMixin, db.Model):
    """Slika profila, staze, komentara ili prelaska.

    Baza ne briše sliku kada se obriše zapis koji je koristi; to radi servis.
    """

    __tablename__ = "images"

    id: Mapped[int] = mapped_column(primary_key=True)
    content_type: Mapped[str] = mapped_column(db.String(50))
    data: Mapped[bytes] = mapped_column(db.LargeBinary, deferred=True)
