"""Profil autora i top lista autora."""
from flask import Blueprint, jsonify

from ..errors import ApiError
from ..services import trails as trail_service
from ..services.auth import role_required

bp = Blueprint("authors", __name__, url_prefix="/authors")


@bp.get("/top")
@role_required()
def top():
    """Autori sa najboljom prosečnom ocenom staza (keširano u Redis-u)."""
    return jsonify(authors=trail_service.top_authors())


@bp.get("/<int:author_id>")
@role_required()
def profile(author_id: int):
    """Osnovni podaci, datum pridruživanja, broj staza, prosečna ocena,
    najviši osvojeni vrh (iz dnevnika prelazaka) i sve staze autora."""
    author = trail_service.load_author_profile(author_id)
    if author is None:
        raise ApiError(404, "author_not_found", "Autor ne postoji.")
    return jsonify(author=trail_service.author_profile_json(author))
