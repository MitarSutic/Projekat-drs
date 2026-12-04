"""Čitanje slika."""
from flask import Blueprint, Response

from ..errors import ApiError
from ..extensions import db
from ..models import Image

bp = Blueprint("images", __name__, url_prefix="/images")


def load_image(image_id: int) -> Image | None:
    return db.session.get(Image, image_id)


@bp.get("/<int:image_id>")
def get_image(image_id: int):
    """Javno, bez prijave, da bi radilo u <img src="...">."""
    image = load_image(image_id)
    if image is None:
        raise ApiError(404, "image_not_found", "Slika ne postoji.")
    # nova slika uvek dobija nov id, pa pregledač sme dugo da je čuva
    return Response(
        image.data,
        mimetype=image.content_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )
