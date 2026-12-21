"""Staze: upiti, statistika (ocene, omiljene), JSON za klijenta, top liste i profil autora.

Rute (api/trails.py, api/authors.py) samo primaju zahtev, a sve što ide u bazu je ovde,
pa testovi zamenjuju ove funkcije lažnim. Funkcije koriste i drugi moduli, npr.
PDF izveštaj može da uzme `top_authors(5)`.
"""
import logging
from dataclasses import dataclass, field

from sqlalchemy.orm import joinedload, selectinload

from ..extensions import db, get_redis
from ..models import (Comment, Favorite, Follow, HikeLog, Image, Rating, Role, Trail,
                      TrailStep, User)
from . import trail_cache, weather_cache

log = logging.getLogger(__name__)

POPULAR_LIMIT = 10
TOP_AUTHORS_LIMIT = 10


@dataclass
class TrailStats:
    rating_avg: float | None = None
    rating_count: int = 0
    favorite_count: int = 0


@dataclass
class ViewerState:
    """Odnos prijavljenog korisnika prema stazi (za dugmad na stranici staze)."""

    rating: int | None = None
    favorite: bool = False
    following: bool = False


@dataclass
class TrailFilters:
    q: str | None = None
    massif: str | None = None
    difficulty: object = None
    trail_type: object = None
    author_id: int | None = None
    sort: str = "newest"
    page: int = 1
    per_page: int = 20


@dataclass
class AuthorProfile:
    user: User
    trails: list = field(default_factory=list)  # [(Trail, TrailStats)]
    rating_avg: float | None = None
    rating_count: int = 0
    highest_summit: dict | None = None


# ---------- JSON ----------

def _iso(value):
    return value.isoformat() if value else None


def _value(member):
    return member.value if member else None


def _round(value):
    return round(float(value), 2) if value is not None else None


def author_json(user: User) -> dict:
    return {
        "id": user.id,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "avatarImageId": user.avatar_image_id,
    }


def trail_summary_json(trail: Trail, stats: TrailStats | None = None) -> dict:
    """Kratak oblik staze za liste."""
    stats = stats or TrailStats()
    return {
        "id": trail.id,
        "name": trail.name,
        "massif": trail.massif,
        "trailType": _value(trail.trail_type),
        "difficulty": _value(trail.difficulty),
        "lengthKm": trail.length_km,
        "ascentM": trail.ascent_m,
        "highestPointM": trail.highest_point_m,
        "durationMinutes": trail.duration_minutes,
        "imageId": trail.image_id,
        "author": author_json(trail.author) if trail.author else None,
        "ratingAvg": _round(stats.rating_avg),
        "ratingCount": stats.rating_count,
        "favoriteCount": stats.favorite_count,
        "createdAt": _iso(trail.created_at),
    }


def trail_json(trail: Trail, stats: TrailStats | None = None, viewer: ViewerState | None = None) -> dict:
    """Pun oblik staze za stranicu staze."""
    viewer = viewer or ViewerState()
    return {
        **trail_summary_json(trail, stats),
        "summitLat": trail.summit_lat,
        "summitLon": trail.summit_lon,
        "season": _value(trail.season),
        "startTime": _value(trail.start_time),
        "groupSize": trail.group_size,
        "equipment": trail.equipment,
        "steps": [step.description for step in trail.steps],
        "isMarked": trail.is_marked,
        "hasWater": trail.has_water,
        "hasLodge": trail.has_lodge,
        "kidFriendly": trail.kid_friendly,
        "petsAllowed": trail.pets_allowed,
        "updatedAt": _iso(trail.updated_at),
        "me": {
            "rating": viewer.rating,
            "favorite": viewer.favorite,
            "following": viewer.following,
        },
    }


# ---------- statistika ----------

def _rating_stats():
    return (
        db.select(
            Rating.trail_id.label("trail_id"),
            db.func.avg(Rating.value).label("avg"),
            db.func.count().label("count"),
        )
        .group_by(Rating.trail_id)
        .subquery()
    )


def _favorite_stats():
    return (
        db.select(Favorite.trail_id.label("trail_id"), db.func.count().label("count"))
        .group_by(Favorite.trail_id)
        .subquery()
    )


def _with_stats(query_filter=None, order=None, limit=None, offset=None):
    """Staze zajedno sa prosečnom ocenom, brojem ocena i brojem omiljenih."""
    ratings = _rating_stats()
    favorites = _favorite_stats()
    query = (
        db.select(
            Trail,
            ratings.c.avg,
            db.func.coalesce(ratings.c.count, 0),
            db.func.coalesce(favorites.c.count, 0),
        )
        .outerjoin(ratings, ratings.c.trail_id == Trail.id)
        .outerjoin(favorites, favorites.c.trail_id == Trail.id)
        .options(joinedload(Trail.author))
    )
    if query_filter is not None:
        query = query.where(*query_filter)
    if order is not None:
        query = query.order_by(*order(ratings, favorites))
    if limit is not None:
        query = query.limit(limit)
    if offset:
        query = query.offset(offset)
    return [
        (trail, TrailStats(avg, int(count), int(favs)))
        for trail, avg, count, favs in db.session.execute(query).all()
    ]


def trail_stats(trail_id: int) -> TrailStats:
    rows = _with_stats([Trail.id == trail_id])
    return rows[0][1] if rows else TrailStats()


def viewer_state(user_id: int, trail_id: int) -> ViewerState:
    rating = db.session.get(Rating, (user_id, trail_id))
    return ViewerState(
        rating=rating.value if rating else None,
        favorite=db.session.get(Favorite, (user_id, trail_id)) is not None,
        following=db.session.get(Follow, (user_id, trail_id)) is not None,
    )


# ---------- pretraga i učitavanje ----------

def _filters(filters: TrailFilters) -> list:
    conditions = []
    if filters.q:
        conditions.append(Trail.name.ilike(f"%{_escape_like(filters.q)}%", escape="\\"))
    if filters.massif:
        conditions.append(Trail.massif.ilike(_escape_like(filters.massif), escape="\\"))
    if filters.difficulty is not None:
        conditions.append(Trail.difficulty == filters.difficulty)
    if filters.trail_type is not None:
        conditions.append(Trail.trail_type == filters.trail_type)
    if filters.author_id is not None:
        conditions.append(Trail.author_id == filters.author_id)
    return conditions


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


SORTS = {
    "newest": lambda r, f: (Trail.created_at.desc(), Trail.id.desc()),
    "rating": lambda r, f: (r.c.avg.desc().nulls_last(), Trail.id.desc()),
    "length": lambda r, f: (Trail.length_km.asc(), Trail.id.asc()),
    "name": lambda r, f: (Trail.name.asc(), Trail.id.asc()),
}


def search_trails(filters: TrailFilters) -> tuple[list, int]:
    """Vraća ([(Trail, TrailStats)], ukupan broj) za traženu stranu."""
    conditions = _filters(filters)
    total = db.session.scalar(
        db.select(db.func.count()).select_from(Trail).where(*conditions)
    )
    items = _with_stats(
        conditions,
        order=SORTS[filters.sort],
        limit=filters.per_page,
        offset=(filters.page - 1) * filters.per_page,
    )
    return items, int(total or 0)


def favorite_trails(user_id: int) -> list:
    """[(Trail, TrailStats)] za omiljene staze korisnika, poslednje dodate prve."""
    added_at = (
        db.select(Favorite.created_at)
        .where(Favorite.user_id == user_id, Favorite.trail_id == Trail.id)
        .correlate(Trail)
        .scalar_subquery()
    )
    return _with_stats(
        [Trail.id.in_(db.select(Favorite.trail_id).where(Favorite.user_id == user_id))],
        order=lambda r, f: (added_at.desc(), Trail.id.desc()),
    )


def list_massifs() -> list[str]:
    return list(db.session.scalars(db.select(Trail.massif).distinct().order_by(Trail.massif)))


def load_trail(trail_id: int) -> Trail | None:
    return db.session.get(
        Trail, trail_id, options=[joinedload(Trail.author), selectinload(Trail.steps)]
    )


# ---------- izmene ----------

def set_steps(trail: Trail, steps: list[str]) -> None:
    trail.steps = [
        TrailStep(position=index, description=text) for index, text in enumerate(steps, start=1)
    ]


def save_new_trail(trail: Trail) -> None:
    db.session.add(trail)
    db.session.commit()
    trail_cache.invalidate_lists()


def save_trail(trail: Trail, old_coords: tuple[float, float] | None = None) -> None:
    db.session.commit()
    trail_cache.invalidate_lists()
    if old_coords is not None:
        forget_weather(trail.id, *old_coords)


def replace_trail_image(trail: Trail, content_type: str, data: bytes) -> None:
    """Postavlja novu sliku staze i briše staru (baza je sama ne briše)."""
    old = trail.image
    trail.image = Image(content_type=content_type, data=data)
    if old is not None:
        db.session.delete(old)
    db.session.commit()


def trail_image_ids(trail: Trail) -> set[int]:
    """Slike koje nestaju sa stazom: njena slika i slike komentara i prelazaka na njoj."""
    ids = {trail.image_id}
    ids.update(db.session.scalars(db.select(Comment.image_id).where(Comment.trail_id == trail.id)))
    ids.update(db.session.scalars(db.select(HikeLog.image_id).where(HikeLog.trail_id == trail.id)))
    ids.discard(None)
    return ids


def delete_trail(trail: Trail) -> None:
    """Briše stazu; baza kaskadno briše deonice, ocene, komentare, prelaske, obaveštenja."""
    image_ids = trail_image_ids(trail)
    coords = (trail.summit_lat, trail.summit_lon)
    trail_id = trail.id
    db.session.delete(trail)
    db.session.flush()
    if image_ids:
        db.session.execute(db.delete(Image).where(Image.id.in_(image_ids)))
    db.session.commit()
    trail_cache.invalidate_lists()
    forget_weather(trail_id, *coords)


def forget_weather(trail_id: int, lat: float, lon: float) -> None:
    """Briše keš prognoze za stare koordinate, osim ako ih koristi i neka druga staza."""
    key = weather_cache.fresh_key(lat, lon)
    nearby = db.session.execute(
        db.select(Trail.summit_lat, Trail.summit_lon).where(
            Trail.id != trail_id,
            Trail.summit_lat.between(lat - 0.01, lat + 0.01),
            Trail.summit_lon.between(lon - 0.01, lon + 0.01),
        )
    ).all()
    if any(weather_cache.fresh_key(*row) == key for row in nearby):
        return
    try:
        weather_cache.invalidate(get_redis(), lat, lon)
    except Exception:
        log.exception("Brisanje keša prognoze nije uspelo")


# ---------- top liste (keširane) ----------

def compute_popular_trails(limit: int = POPULAR_LIMIT) -> list[dict]:
    """Najpopularnije staze: po prosečnoj oceni, pa po broju omiljenih i broju ocena."""
    rows = _with_stats(
        order=lambda r, f: (
            r.c.avg.desc().nulls_last(),
            db.func.coalesce(f.c.count, 0).desc(),
            db.func.coalesce(r.c.count, 0).desc(),
            Trail.id.asc(),
        ),
        limit=limit,
    )
    return [trail_summary_json(trail, stats) for trail, stats in rows]


def popular_trails() -> list[dict]:
    return trail_cache.cached(
        trail_cache.POPULAR_TRAILS_KEY, trail_cache.POPULAR_TRAILS_TTL, compute_popular_trails
    )


def _author_rating_rows(author_filter=None, limit=None):
    """(User, prosek, broj ocena, broj staza) za autore sa bar jednom ocenom."""
    trail_counts = (
        db.select(Trail.author_id.label("author_id"), db.func.count().label("count"))
        .group_by(Trail.author_id)
        .subquery()
    )
    avg = db.func.avg(Rating.value)
    query = (
        db.select(User, avg, db.func.count(Rating.value), trail_counts.c.count)
        .join(Trail, Trail.author_id == User.id)
        .join(Rating, Rating.trail_id == Trail.id)
        .join(trail_counts, trail_counts.c.author_id == User.id)
        .group_by(User.id, trail_counts.c.count)
        .order_by(avg.desc(), db.func.count(Rating.value).desc(), User.id.asc())
    )
    if author_filter is not None:
        query = query.where(author_filter)
    if limit is not None:
        query = query.limit(limit)
    return db.session.execute(query).all()


def compute_top_authors(limit: int = TOP_AUTHORS_LIMIT) -> list[dict]:
    """Autori po prosečnoj oceni svih svojih staza (samo oni sa bar jednom ocenom)."""
    return [
        {
            **author_json(user),
            "ratingAvg": _round(avg),
            "ratingCount": int(count),
            "trailCount": int(trails),
        }
        for user, avg, count, trails in _author_rating_rows(limit=limit)
    ]


def top_authors(limit: int = TOP_AUTHORS_LIMIT) -> list[dict]:
    """Keširana top lista; PDF izveštaj može da uzme prvih 5."""
    authors = trail_cache.cached(
        trail_cache.TOP_AUTHORS_KEY, trail_cache.TOP_AUTHORS_TTL, compute_top_authors
    )
    return authors[:limit]


# ---------- profil autora ----------

def load_author_profile(user_id: int) -> AuthorProfile | None:
    """Profil autora ili None ako korisnik ne postoji ili nije autor (i nema staza)."""
    user = db.session.get(User, user_id)
    if user is None:
        return None

    trails = _with_stats(
        [Trail.author_id == user_id], order=lambda r, f: (Trail.created_at.desc(), Trail.id.desc())
    )
    if user.role != Role.AUTHOR and not trails:
        return None

    profile = AuthorProfile(user=user, trails=trails)
    rows = _author_rating_rows(author_filter=User.id == user_id)
    if rows:
        _, avg, count, _ = rows[0]
        profile.rating_avg, profile.rating_count = avg, int(count)

    # najviši vrh koji je autor osvojio: najveća nadmorska visina među stazama iz njegovog dnevnika
    summit = db.session.execute(
        db.select(Trail.id, Trail.name, Trail.highest_point_m, HikeLog.hiked_on)
        .join(HikeLog, HikeLog.trail_id == Trail.id)
        .where(HikeLog.user_id == user_id)
        .order_by(Trail.highest_point_m.desc(), HikeLog.hiked_on.asc())
        .limit(1)
    ).first()
    if summit is not None:
        profile.highest_summit = {
            "trailId": summit.id,
            "trailName": summit.name,
            "highestPointM": summit.highest_point_m,
            "hikedOn": _iso(summit.hiked_on),
        }
    return profile


def author_profile_json(profile: AuthorProfile) -> dict:
    user = profile.user
    return {
        **author_json(user),
        "country": user.country,
        "role": _value(user.role),
        "joinedAt": _iso(user.created_at),
        "trailCount": len(profile.trails),
        "ratingAvg": _round(profile.rating_avg),
        "ratingCount": profile.rating_count,
        "highestSummit": profile.highest_summit,
        "trails": [trail_summary_json(trail, stats) for trail, stats in profile.trails],
    }
