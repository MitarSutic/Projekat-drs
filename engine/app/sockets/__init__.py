"""Socket.IO: svaki prijavljeni korisnik ulazi u svoju sobu "user:<id>".

Servisi i worker šalju poruke baš u tu sobu (npr. "storm:alert").
"""
import logging

from flask_jwt_extended import decode_token
from flask_socketio import join_room

from ..extensions import socketio

log = logging.getLogger(__name__)


def user_room(user_id) -> str:
    return f"user:{user_id}"


@socketio.on("connect")
def on_connect(auth=None):
    """Veza je dozvoljena i bez prijave (početna strana), ali soba samo sa važećim tokenom."""
    token = (auth or {}).get("token") if isinstance(auth, dict) else None
    if not token:
        return
    try:
        user_id = decode_token(token)["sub"]
    except Exception:
        log.info("Socket.IO: neispravan token, veza ostaje bez sobe")
        return
    join_room(user_room(user_id))
