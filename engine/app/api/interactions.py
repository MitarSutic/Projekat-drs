"""Ocene, omiljene staze, praćenje i komentari.

Ocena: od 1 do 5, jedna po korisniku (može da se promeni); autor ne ocenjuje svoju stazu.
Praćenje: pratilac dobija obaveštenja o stazi (npr. upozorenja o nevremenu).
Komentar: autor staze dobija imejl (šalje ga worker, ruta ne čeka).
"""
import logging

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from ..errors import ApiError
from ..extensions import db
from ..models import Comment, Favorite, Follow, Image, Rating, Trail, User
from ..schemas.comment import CommentSchema, comment_json
from ..schemas.rating import RatingSchema
from ..services.auth import current_user, role_required
from ..services.images import read_image_upload
from ..services.queue import enqueue
from ..services.trail_cache import invalidate_lists
from ..services.trails import favorite_trails, trail_stats, trail_summary_json

bp = Blueprint("interactions", __name__)
log = logging.getLogger(__name__)


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def load_trail(trail_id: int) -> Trail | None:
    return db.session.get(Trail, trail_id)


def save_rating(user_id: int, trail_id: int, value: int) -> None:
    """Upisuje prvu ocenu ili menja postojeću."""
    rating = db.session.get(Rating, (user_id, trail_id))
    if rating is None:
        db.session.add(Rating(user_id=user_id, trail_id=trail_id, value=value))
    else:
        rating.value = value
    try:
        db.session.commit()
    except IntegrityError:
        # dva istovremena zahteva: ocena je u međuvremenu upisana, pa se samo menja
        db.session.rollback()
        db.session.execute(
            db.update(Rating)
            .where(Rating.user_id == user_id, Rating.trail_id == trail_id)
            .values(value=value)
        )
        db.session.commit()


def find_favorite(user_id: int, trail_id: int) -> Favorite | None:
    return db.session.get(Favorite, (user_id, trail_id))


def add_favorite(user_id: int, trail_id: int) -> None:
    db.session.add(Favorite(user_id=user_id, trail_id=trail_id))
    try:
        db.session.commit()
    except IntegrityError:
        # dva istovremena zahteva: staza je već među omiljenim, pa je ishod isti
        db.session.rollback()


def remove_favorite(user_id: int, trail_id: int) -> None:
    db.session.execute(
        db.delete(Favorite).where(Favorite.user_id == user_id, Favorite.trail_id == trail_id)
    )
    db.session.commit()


def find_follow(user_id: int, trail_id: int) -> Follow | None:
    return db.session.get(Follow, (user_id, trail_id))


def add_follow(user_id: int, trail_id: int) -> None:
    db.session.add(Follow(user_id=user_id, trail_id=trail_id))
    try:
        db.session.commit()
    except IntegrityError:
        # dva istovremena zahteva: praćenje je već upisano, pa je ishod isti
        db.session.rollback()


def remove_follow(user_id: int, trail_id: int) -> None:
    db.session.execute(
        db.delete(Follow).where(Follow.user_id == user_id, Follow.trail_id == trail_id)
    )
    db.session.commit()


def list_comments(trail_id: int) -> list[Comment]:
    return list(db.session.scalars(
        db.select(Comment)
        .options(joinedload(Comment.user))
        .where(Comment.trail_id == trail_id)
        .order_by(Comment.created_at.desc(), Comment.id.desc())
    ))


def load_comment(comment_id: int) -> Comment | None:
    return db.session.get(Comment, comment_id)


def save_comment(comment: Comment) -> None:
    db.session.add(comment)
    db.session.commit()


def replace_comment_image(comment: Comment, content_type: str, data: bytes) -> None:
    """Postavlja novu sliku komentara i briše staru (baza je sama ne briše)."""
    old = comment.image
    comment.image = Image(content_type=content_type, data=data)
    if old is not None:
        db.session.delete(old)
    db.session.commit()


# ---------- imejl autoru staze ----------

def comment_email(comment: Comment, trail: Trail, commenter: User) -> dict:
    """Ko je ostavio komentar, na koju stazu i tekst komentara."""
    author = trail.author
    body = (
        f"Zdravo {author.first_name},\n\n"
        f"Na vašoj stazi „{trail.name}“ je nov komentar.\n\n"
        f"Komentar od: {commenter.first_name} {commenter.last_name}\n"
        f"Naslov: {comment.title}\n\n"
        f"{comment.text}\n\n"
        "Planinarske staze"
    )
    return {"to": author.email, "subject": f"Nov komentar na stazi „{trail.name}“", "body": body}


def notify_trail_author(comment: Comment, trail: Trail, commenter: User) -> None:
    """Imejl šalje worker; ako red poslova ne radi, komentar ostaje sačuvan."""
    try:
        enqueue("send_email", comment_email(comment, trail, commenter))
    except Exception:
        log.exception("Imejl o komentaru %s nije dodat u red", comment.id)


# ---------- pomoćne ----------

def trail_or_404(trail_id: int) -> Trail:
    trail = load_trail(trail_id)
    if trail is None:
        raise ApiError(404, "trail_not_found", "Staza ne postoji.")
    return trail


def own_comment(comment_id: int) -> Comment:
    comment = load_comment(comment_id)
    if comment is None:
        raise ApiError(404, "comment_not_found", "Komentar ne postoji.")
    if comment.user_id != current_user().id:
        raise ApiError(403, "not_comment_owner", "Samo autor komentara može da ga menja.")
    return comment


# ---------- ocene ----------

@bp.put("/trails/<int:trail_id>/rating")
@role_required()
def rate_trail(trail_id: int):
    trail = trail_or_404(trail_id)
    user = current_user()
    if trail.author_id == user.id:
        raise ApiError(403, "own_trail", "Ne možete da ocenite svoju stazu.")
    value = RatingSchema().load(request.get_json(silent=True) or {})["value"]
    save_rating(user.id, trail.id, value)
    invalidate_lists()
    stats = trail_stats(trail_id)
    average = stats.rating_avg
    return jsonify(
        rating=value,
        ratingAvg=round(float(average), 2) if average is not None else None,
        ratingCount=stats.rating_count,
    )


# ---------- omiljene staze ----------

@bp.post("/trails/<int:trail_id>/favorite")
@role_required()
def favorite_trail(trail_id: int):
    trail = trail_or_404(trail_id)
    user = current_user()
    if find_favorite(user.id, trail.id) is None:
        add_favorite(user.id, trail.id)
        invalidate_lists()
    return jsonify(favorite=True, favoriteCount=trail_stats(trail_id).favorite_count)


@bp.delete("/trails/<int:trail_id>/favorite")
@role_required()
def unfavorite_trail(trail_id: int):
    trail = trail_or_404(trail_id)
    remove_favorite(current_user().id, trail.id)
    invalidate_lists()
    return jsonify(favorite=False, favoriteCount=trail_stats(trail_id).favorite_count)


@bp.get("/me/favorites")
@role_required()
def my_favorites():
    """Moje omiljene staze, poslednje dodate prve."""
    rows = favorite_trails(current_user().id)
    return jsonify(trails=[trail_summary_json(trail, stats) for trail, stats in rows])


# ---------- praćenje ----------

@bp.post("/trails/<int:trail_id>/follow")
@role_required()
def follow_trail(trail_id: int):
    trail = trail_or_404(trail_id)
    user = current_user()
    if find_follow(user.id, trail.id) is None:
        add_follow(user.id, trail.id)
    return jsonify(following=True)


@bp.delete("/trails/<int:trail_id>/follow")
@role_required()
def unfollow_trail(trail_id: int):
    trail = trail_or_404(trail_id)
    remove_follow(current_user().id, trail.id)
    return jsonify(following=False)


# ---------- komentari ----------

@bp.get("/trails/<int:trail_id>/comments")
@role_required()
def trail_comments(trail_id: int):
    """Komentari staze, najnoviji prvi."""
    trail = trail_or_404(trail_id)
    return jsonify(comments=[comment_json(comment) for comment in list_comments(trail.id)])


@bp.post("/trails/<int:trail_id>/comments")
@role_required()
def create_comment(trail_id: int):
    trail = trail_or_404(trail_id)
    data = CommentSchema().load(request.get_json(silent=True) or {})
    user = current_user()
    comment = Comment(user_id=user.id, user=user, trail_id=trail.id, trail=trail, **data)
    save_comment(comment)
    if trail.author_id != user.id:  # autor ne dobija imejl o svom komentaru
        notify_trail_author(comment, trail, user)
    return jsonify(comment=comment_json(comment)), 201


@bp.put("/comments/<int:comment_id>/image")
@role_required()
def upload_comment_image(comment_id: int):
    comment = own_comment(comment_id)
    content_type, data = read_image_upload(request.files.get("image"))
    replace_comment_image(comment, content_type, data)
    return jsonify(comment=comment_json(comment))
