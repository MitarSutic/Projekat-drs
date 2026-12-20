"""Komentar na stazi: validacija ulaza i JSON za klijenta (camelCase)."""
from ..models import Comment
from .auth import BaseSchema, text_field
from .hike import person_json

MAX_TITLE_LENGTH = 150
MAX_TEXT_LENGTH = 2000


class CommentSchema(BaseSchema):
    """Naslov i tekst; slika se šalje posebno (PUT /api/comments/<id>/image)."""

    title = text_field("title", MAX_TITLE_LENGTH)
    text = text_field("text", MAX_TEXT_LENGTH)


def comment_json(comment: Comment) -> dict:
    return {
        "id": comment.id,
        "trailId": comment.trail_id,
        "title": comment.title,
        "text": comment.text,
        "imageId": comment.image_id,
        "createdAt": comment.created_at.isoformat() if comment.created_at else None,
        "user": person_json(comment.user),
    }
