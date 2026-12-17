"""Ocene, omiljene staze, praćenje i komentari.

Praćenje: pratilac dobija obaveštenja o stazi (npr. upozorenja o nevremenu).
Komentar: autor staze dobija imejl (šalje ga worker, ruta ne čeka).
"""
import logging

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from ..errors import ApiError
from ..extensions import db
from ..models import Comment, Follow, Image, Trail, User
from ..schemas.comment import CommentSchema, comment_json
from ..services.auth import current_user, role_required
from ..services.images import read_image_upload
from ..services.queue import enqueue

bp = Blueprint("interactions", __name__)
log = logging.getLogger(__name__)


# ---------- rad sa bazom (u testovima se zamenjuje) ----------

def load_trail(trail_id: int) -> Trail | None:
    return db.session.get(Trail, trail_id)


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
