"""Planinarske staze: lista, pretraga, najpopularnije, detalji, dodavanje, izmena, brisanje, slika.

Stazu dodaje samo autor, a menja i briše samo autor koji ju je objavio.
Prognoza za stazu je u api/weather.py, a ocene, omiljene, praćenje i komentari u
api/interactions.py.
"""
from flask import Blueprint, jsonify, request

from ..errors import ApiError
from ..models import Difficulty, Role, Trail, TrailType
from ..schemas.trail import TrailSchema
from ..services import trails as trail_service
from ..services.auth import current_user, role_required
from ..services.images import read_image_upload

bp = Blueprint("trails", __name__, url_prefix="/trails")

MAX_PER_PAGE = 50


# ---------- pomoćne ----------

def _int_arg(name: str, default: int, low: int, high: int) -> int:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ApiError(422, "validation_error", "Podaci nisu ispravni.", {name: ["Unesite ceo broj."]})
    return min(max(value, low), high)


def _enum_arg(name: str, enum_class):
    raw = request.args.get(name)
    if not raw:
        return None
    try:
        return enum_class(raw.upper())
    except ValueError:
        raise ApiError(
            422, "validation_error", "Podaci nisu ispravni.", {name: ["Nepoznata vrednost."]}
        )


def _read_filters() -> trail_service.TrailFilters:
    sort = request.args.get("sort", "newest")
    if sort not in trail_service.SORTS:
        raise ApiError(
            422, "validation_error", "Podaci nisu ispravni.", {"sort": ["Nepoznato sortiranje."]}
        )
    author = request.args.get("authorId")
    return trail_service.TrailFilters(
        q=(request.args.get("q") or "").strip() or None,
        massif=(request.args.get("massif") or "").strip() or None,
        difficulty=_enum_arg("difficulty", Difficulty),
        trail_type=_enum_arg("trailType", TrailType),
        author_id=_int_arg("authorId", 0, 0, 2**31 - 1) if author else None,
        sort=sort,
        page=_int_arg("page", 1, 1, 10_000),
        per_page=_int_arg("perPage", 20, 1, MAX_PER_PAGE),
    )


def get_trail_or_404(trail_id: int) -> Trail:
    trail = trail_service.load_trail(trail_id)
    if trail is None:
        raise ApiError(404, "trail_not_found", "Staza ne postoji.")
    return trail


def own_trail(trail_id: int) -> Trail:
    """Staza koju sme da menja prijavljeni korisnik (samo autor koji ju je objavio)."""
    trail = get_trail_or_404(trail_id)
    if trail.author_id != current_user().id:
        raise ApiError(403, "not_trail_author", "Samo autor staze može da je menja ili briše.")
    return trail


def apply_data(trail: Trail, data: dict) -> None:
    steps = data.pop("steps")
    for name, value in data.items():
        setattr(trail, name, value)
    trail_service.set_steps(trail, steps)


def details(trail: Trail):
    user = current_user()
    return trail_service.trail_json(
        trail,
        trail_service.trail_stats(trail.id),
        trail_service.viewer_state(user.id, trail.id),
    )


# ---------- čitanje ----------

@bp.get("")
@role_required()
def list_trails():
    """?q=&massif=&difficulty=&trailType=&authorId=&sort=newest|rating|length|name&page=&perPage="""
    filters = _read_filters()
    items, total = trail_service.search_trails(filters)
    return jsonify(
        trails=[trail_service.trail_summary_json(trail, stats) for trail, stats in items],
        total=total,
        page=filters.page,
        perPage=filters.per_page,
    )


@bp.get("/popular")
@role_required()
def popular():
    return jsonify(trails=trail_service.popular_trails())


@bp.get("/massifs")
@role_required()
def massifs():
    """Planinski masivi koji već postoje (za filter i predloge u formi)."""
    return jsonify(massifs=trail_service.list_massifs())


@bp.get("/<int:trail_id>")
@role_required()
def get_trail(trail_id: int):
    return jsonify(trail=details(get_trail_or_404(trail_id)))


# ---------- izmene ----------

@bp.post("")
@role_required(Role.AUTHOR)
def create_trail():
    data = TrailSchema().load(request.get_json(silent=True) or {})
    trail = Trail(author=current_user())
    apply_data(trail, data)
    trail_service.save_new_trail(trail)
    return jsonify(trail=details(trail)), 201


@bp.put("/<int:trail_id>")
@role_required()
def update_trail(trail_id: int):
    trail = own_trail(trail_id)
    data = TrailSchema().load(request.get_json(silent=True) or {})
    old_coords = (trail.summit_lat, trail.summit_lon)
    apply_data(trail, data)
    moved = old_coords != (trail.summit_lat, trail.summit_lon)
    trail_service.save_trail(trail, old_coords if moved else None)
    return jsonify(trail=details(trail))


@bp.delete("/<int:trail_id>")
@role_required()
def remove_trail(trail_id: int):
    trail_service.delete_trail(own_trail(trail_id))
    return "", 204


@bp.put("/<int:trail_id>/image")
@role_required()
def upload_image(trail_id: int):
    trail = own_trail(trail_id)
    content_type, data = read_image_upload(request.files.get("image"))
    trail_service.replace_trail_image(trail, content_type, data)
    return jsonify(trail=details(trail))
