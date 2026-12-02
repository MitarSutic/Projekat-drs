"""Upozorenja o nevremenu za staze koje neko prati.

Poziva ih scheduler u worker procesu na svakih 30 minuta.
"""
import logging
from datetime import timedelta

from flask import current_app

from ..extensions import db, get_redis, socketio
from ..models import Follow, Notification, NotificationType, Trail
from ..sockets import user_room
from . import weather
from .weather_client import WeatherUnavailable

log = logging.getLogger(__name__)

THUNDERSTORM_CODES = {95, 96, 99}
DEFAULT_THRESHOLDS = {"wind_kmh": 60.0, "precipitation_mm_h": 10.0}
ALERT_TTL = int(timedelta(hours=24).total_seconds())


def alert_key(trail_id: int, alert_type: str = "STORM") -> str:
    return f"alert:{trail_id}:{alert_type}"


def detect_storm(hourly: list[dict], thresholds: dict | None = None) -> list[str]:
    """Vraća razloge (prazna lista = nema nevremena) za satnu prognozu od 24 h."""
    limits = thresholds or DEFAULT_THRESHOLDS
    reasons = []
    wind = max((h["wind_speed"] for h in hourly), default=0)
    rain = max((h["precipitation"] for h in hourly), default=0)
    if wind > limits["wind_kmh"]:
        reasons.append(f"jak vetar do {wind:.0f} km/h")
    if rain > limits["precipitation_mm_h"]:
        reasons.append(f"obilne padavine do {rain:.0f} mm/h")
    if any(h["weather_code"] in THUNDERSTORM_CODES for h in hourly):
        reasons.append("grmljavina")
    return reasons


def find_followed_trails() -> list[dict]:
    """Staze sa bar jednim pratiocem (svaka se proverava jednom)."""
    rows = db.session.execute(
        db.select(Trail.id, Trail.name, Trail.summit_lat, Trail.summit_lon)
        .where(Trail.id.in_(db.select(Follow.trail_id)))
        .order_by(Trail.id)
    ).all()
    return [
        {"id": r.id, "name": r.name, "lat": r.summit_lat, "lon": r.summit_lon} for r in rows
    ]


def create_notifications(trail_id: int, message: str) -> list[tuple[int, int]]:
    """Upisuje obaveštenje svakom pratiocu. Vraća parove (id korisnika, id obaveštenja)."""
    follower_ids = db.session.scalars(
        db.select(Follow.user_id).where(Follow.trail_id == trail_id)
    ).all()
    notifications = [
        Notification(
            user_id=user_id, trail_id=trail_id, type=NotificationType.STORM, message=message
        )
        for user_id in follower_ids
    ]
    db.session.add_all(notifications)
    db.session.commit()
    return [(n.user_id, n.id) for n in notifications]


def push_alert(user_id: int, notification_id: int, trail: dict, message: str) -> None:
    """Šalje događaj uživo; stiže i iz worker procesa jer socketio koristi Redis."""
    socketio.emit(
        "storm:alert",
        {
            "notification_id": notification_id,
            "trail_id": trail["id"],
            "trail_name": trail["name"],
            "message": message,
        },
        to=user_room(user_id),
    )


def check_storms(
    redis=None,
    thresholds: dict | None = None,
    trails=find_followed_trails,
    conditions=weather.get_conditions,
    notify=create_notifications,
    push=push_alert,
) -> int:
    """Obilazi praćene staze. Vraća broj poslatih upozorenja (po stazi)."""
    redis = redis or get_redis()
    thresholds = thresholds or current_app.config.get("STORM_THRESHOLDS", DEFAULT_THRESHOLDS)
    sent = 0

    for trail in trails():
        try:
            result = conditions(trail["lat"], trail["lon"])
        except WeatherUnavailable:
            log.warning("Staza %s: nema prognoze, preskačem", trail["id"])
            continue
        if result["stale"]:
            continue  # ne alarmiramo na osnovu starih podataka

        reasons = detect_storm(result["forecast"]["hourly"], thresholds)
        if not reasons:
            continue

        # jedno upozorenje po stazi na 24 h; SET NX je atomski
        if not redis.set(alert_key(trail["id"]), "1", nx=True, ex=ALERT_TTL):
            continue

        message = (
            f"Upozorenje: na stazi „{trail['name']}“ se u narednih 24 h očekuje nevreme "
            f"({', '.join(reasons)})."
        )
        try:
            created = notify(trail["id"], message)
        except Exception:
            redis.delete(alert_key(trail["id"]))  # pokušaćemo u sledećem ciklusu
            log.exception("Staza %s: upis obaveštenja nije uspeo", trail["id"])
            continue

        for user_id, notification_id in created:
            try:
                push(user_id, notification_id, trail, message)
            except Exception:
                log.exception("Slanje uživo nije uspelo (korisnik %s)", user_id)
        sent += 1
        log.info("Staza %s: upozorenje poslato (%s pratilaca)", trail["id"], len(created))

    return sent
