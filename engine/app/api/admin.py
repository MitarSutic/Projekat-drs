"""Korisnici, zahtevi i statistika (samo administrator)."""
from flask import Blueprint

bp = Blueprint("admin", __name__, url_prefix="/admin")
