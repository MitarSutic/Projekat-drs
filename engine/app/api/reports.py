"""PDF izveštaji (samo administrator)."""
from flask import Blueprint

bp = Blueprint("reports", __name__, url_prefix="/admin/reports")
