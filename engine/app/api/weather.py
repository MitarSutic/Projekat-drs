"""Uslovi na vrhu."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models import Trail
from ..services import weather
from ..services.weather_client import WeatherUnavailable

bp = Blueprint("weather", __name__)


def load_summit(trail_id: int) -> tuple[float, float]:
    """Koordinate vrha staze; 404 ako staza ne postoji."""
    row = db.session.execute(
        db.select(Trail.summit_lat, Trail.summit_lon).where(Trail.id == trail_id)
    ).first()
    if row is None:
        raise ApiError(404, "trail_not_found", "Staza ne postoji.")
    return row.summit_lat, row.summit_lon


@bp.get("/trails/<int:trail_id>/weather")
@jwt_required()
def trail_weather(trail_id: int):
    lat, lon = load_summit(trail_id)
    try:
        conditions = weather.get_conditions(lat, lon)
    except WeatherUnavailable:
        raise ApiError(
            503, "weather_unavailable", "Prognoza trenutno nije dostupna. Pokušajte kasnije."
        )
    return jsonify(trail_id=trail_id, summit={"lat": lat, "lon": lon}, **conditions)
