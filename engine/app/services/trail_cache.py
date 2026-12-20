"""Keš lista u Redis-u: najpopularnije staze i top autori.

Strategija: liste se čuvaju kao JSON sa TTL-om (staze 5 min, autori 10 min) i brišu se
odmah kada se promene podaci od kojih zavise. Zato svaka izmena koja utiče na ocene,
omiljene ili staze posle commit-a poziva:

    from ..services.trail_cache import invalidate_lists
    invalidate_lists()

(nova, izmenjena ili obrisana staza, nova ili promenjena ocena, dodata ili uklonjena
omiljena staza, obrisan korisnik).

Ako Redis ne radi, liste se računaju direktno iz baze, pa stranica i dalje radi.
"""
import json
import logging
from typing import Callable

from ..extensions import get_redis

log = logging.getLogger(__name__)

POPULAR_TRAILS_KEY = "cache:trails:popular"
POPULAR_TRAILS_TTL = 5 * 60
TOP_AUTHORS_KEY = "cache:authors:top"
TOP_AUTHORS_TTL = 10 * 60


def cached(key: str, ttl: int, compute: Callable[[], list]) -> list:
    """Vraća listu iz keša; ako je nema, računa je, upisuje sa TTL-om i vraća."""
    try:
        raw = get_redis().get(key)
        if raw:
            return json.loads(raw)
    except Exception:
        log.exception("Čitanje keša %s nije uspelo, računam iz baze", key)
        return compute()

    value = compute()
    try:
        get_redis().set(key, json.dumps(value), ex=ttl)
    except Exception:
        log.exception("Upis keša %s nije uspeo", key)
    return value


def invalidate_lists() -> None:
    """Briše obe liste; sledeći zahtev ih računa iznova."""
    try:
        get_redis().delete(POPULAR_TRAILS_KEY, TOP_AUTHORS_KEY)
    except Exception:
        # keš ionako ističe po TTL-u, pa greška ne prekida zahtev
        log.exception("Brisanje keša lista nije uspelo")
