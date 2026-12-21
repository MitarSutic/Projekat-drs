"""Dnevnik prelazaka i rekord staze.

Prelazak beleži svaki prijavljeni korisnik (planinar ili autor), a menja i briše ga samo
korisnik koji ga je zabeležio. O novom prelasku pratioci staze dobijaju obaveštenje uživo.
"""
import logging

from flask import Blueprint, jsonify, request
from sqlalchemy.orm import joinedload

from ..errors import ApiError
from ..extensions import db
from ..models import HikeLog, Image, Trail
from ..schemas.hike import HikeSchema, hike_json
from ..services.auth import current_user, role_required
from ..services.images import read_image_upload
from ..services.notifications import notify_followers

bp = Blueprint("hikes", __name__)
log = logging.getLogger(__name__)

# U rekord ulaze samo prelasci sa bar 95% dužine staze, da kraći put ne bi postao "najbrži".
RECORD_MIN_SHARE = 0.95


def record_min_distance(trail_length_km: float) -> float:
    """Najmanja pređena distanca (km) sa kojom prelazak ulazi u rekord."""
    return round(trail_length_km * RECORD_MIN_SHARE, 2)


def pick_record(hikes: list[HikeLog], trail_length_km: float) -> HikeLog | None:
    """Najbrži prelazak među onima sa dovoljno pređenih kilometara.

    Kod istog trajanja rekord pripada ranijem prelasku.
    """
    minimum = record_min_distance(trail_length_km)
    candidates = [hike for hike in hikes if hike.distance_km >= minimum]
    if not candidates:
        return None
    return min(candidates, key=lambda hike: (hike.duration_minutes, hike.hiked_on, hike.id or 0))


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def load_trail(trail_id: int) -> Trail | None:
    return db.session.get(Trail, trail_id)


def list_trail_hikes(trail_id: int) -> list[HikeLog]:
    # staza je već učitana (load_trail), pa se uz zapis učitava samo korisnik
    return list(db.session.scalars(
        db.select(HikeLog)
        .options(joinedload(HikeLog.user))
        .where(HikeLog.trail_id == trail_id)
        .order_by(HikeLog.hiked_on.desc(), HikeLog.id.desc())
    ))


def list_user_hikes(user_id: int) -> list[HikeLog]:
    # korisnik je već učitan (current_user), pa se uz zapis učitava samo staza
    return list(db.session.scalars(
        db.select(HikeLog)
        .options(joinedload(HikeLog.trail))
        .where(HikeLog.user_id == user_id)
        .order_by(HikeLog.hiked_on.desc(), HikeLog.id.desc())
    ))


def load_hike(hike_id: int) -> HikeLog | None:
    return db.session.get(HikeLog, hike_id)


def save_hike(hike: HikeLog) -> None:
    db.session.add(hike)
    db.session.commit()


def save_changes() -> None:
    db.session.commit()


def delete_hike(hike: HikeLog) -> None:
    """Briše zapis i njegovu sliku (baza sama ne briše sliku)."""
    image = hike.image
    db.session.delete(hike)
    if image is not None:
        db.session.delete(image)
    db.session.commit()


def replace_hike_image(hike: HikeLog, content_type: str, data: bytes) -> None:
    """Postavlja novu sliku prelaska i briše staru."""
    old = hike.image
    hike.image = Image(content_type=content_type, data=data)
    if old is not None:
        db.session.delete(old)
    db.session.commit()


# ---------- pomoćne ----------

def trail_or_404(trail_id: int) -> Trail:
    trail = load_trail(trail_id)
    if trail is None:
        raise ApiError(404, "trail_not_found", "Staza ne postoji.")
    return trail


def own_hike(hike_id: int) -> HikeLog:
    """Zapis koji sme da menja prijavljeni korisnik (samo onaj ko ga je zabeležio)."""
    hike = load_hike(hike_id)
    if hike is None:
        raise ApiError(404, "hike_not_found", "Zapis o prelasku ne postoji.")
    if hike.user_id != current_user().id:
        raise ApiError(403, "not_hike_owner", "Samo korisnik koji je zabeležio prelazak može da ga menja.")
    return hike


def notify_new_hike(hike: HikeLog) -> None:
    """Prelazak je već sačuvan, pa zahtev uspeva i ako obaveštavanje pratilaca ne uspe."""
    hike_id = hike.id
    try:
        notify_followers(hike)
    except Exception:
        db.session.rollback()
        log.exception("Pratioci nisu obavešteni o prelasku %s", hike_id)


# ---------- rute ----------

@bp.get("/trails/<int:trail_id>/hikes")
@role_required()
def trail_hikes(trail_id: int):
    """Svi prelasci staze (najnoviji prvi) i rekord."""
    trail = trail_or_404(trail_id)
    hikes = list_trail_hikes(trail.id)
    record = pick_record(hikes, trail.length_km)
    return jsonify(
        hikes=[hike_json(hike) for hike in hikes],
        record=hike_json(record) if record else None,
        recordMinDistanceKm=record_min_distance(trail.length_km),
    )


@bp.post("/trails/<int:trail_id>/hikes")
@role_required()
def create_hike(trail_id: int):
    trail = trail_or_404(trail_id)
    data = HikeSchema().load(request.get_json(silent=True) or {})
    user = current_user()
    hike = HikeLog(user_id=user.id, user=user, trail_id=trail.id, trail=trail, **data)
    save_hike(hike)
    body = hike_json(hike)
    notify_new_hike(hike)
    return jsonify(hike=body), 201


@bp.get("/me/hikes")
@role_required()
def my_hikes():
    return jsonify(hikes=[hike_json(hike) for hike in list_user_hikes(current_user().id)])


@bp.put("/hikes/<int:hike_id>")
@role_required()
def update_hike(hike_id: int):
    hike = own_hike(hike_id)
    data = HikeSchema().load(request.get_json(silent=True) or {})
    for name, value in data.items():
        setattr(hike, name, value)
    save_changes()
    return jsonify(hike=hike_json(hike))


@bp.delete("/hikes/<int:hike_id>")
@role_required()
def remove_hike(hike_id: int):
    delete_hike(own_hike(hike_id))
    return "", 204


@bp.put("/hikes/<int:hike_id>/image")
@role_required()
def upload_hike_image(hike_id: int):
    hike = own_hike(hike_id)
    content_type, data = read_image_upload(request.files.get("image"))
    replace_hike_image(hike, content_type, data)
    return jsonify(hike=hike_json(hike))
