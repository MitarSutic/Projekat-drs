"""Prijava, blokada posle neuspešnih pokušaja, odjava i provera uloga.

Ostali moduli koriste:
    from ..services.auth import current_user, role_required

    @bp.post("/trails")
    @role_required(Role.AUTHOR)          # samo autor
    def create_trail():
        author = current_user()
        ...

    @bp.get("/me/favorites")
    @role_required()                     # bilo koji prijavljeni korisnik
    def my_favorites(): ...
"""
import time
from functools import wraps

from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from ..errors import ApiError
from ..extensions import db, get_redis, jwt
from ..models import Role, User

MAX_FAILURES = 3            # posle treće greške nalog se zaključava
LOCK_SECONDS = 15 * 60      # na 15 minuta


def fail_key(email: str) -> str:
    return f"auth:fail:{email}"


def lock_key(email: str) -> str:
    return f"auth:lock:{email}"


def blacklist_key(jti: str) -> str:
    return f"jwt:blacklist:{jti}"


# ---------- blokada posle neuspešnih prijava ----------

def lock_seconds_left(email: str) -> int:
    """Koliko sekundi je nalog još zaključan (0 ako nije)."""
    ttl = get_redis().ttl(lock_key(email))
    return max(int(ttl or 0), 0)


def register_failure(email: str) -> int:
    """Beleži neuspešnu prijavu i vraća broj preostalih pokušaja (0 = upravo zaključan)."""
    redis = get_redis()
    failures = redis.incr(fail_key(email))
    if failures == 1:
        redis.expire(fail_key(email), LOCK_SECONDS)
    if failures >= MAX_FAILURES:
        redis.set(lock_key(email), "1", ex=LOCK_SECONDS)
        redis.delete(fail_key(email))
        return 0
    return MAX_FAILURES - failures


def clear_failures(email: str) -> None:
    get_redis().delete(fail_key(email))


# ---------- odjava (crna lista tokena) ----------

def revoke_token(jti: str, expires_at: int) -> None:
    """Token ostaje na crnoj listi dok sam ne istekne, posle toga ionako ne važi."""
    seconds = max(int(expires_at - time.time()), 1)
    get_redis().set(blacklist_key(jti), "1", ex=seconds)


def token_is_revoked(jti: str) -> bool:
    try:
        return bool(get_redis().exists(blacklist_key(jti)))
    except Exception:
        # bez Redis-a ne možemo da znamo da li je korisnik odjavljen, pa ne puštamo zahtev
        raise ApiError(503, "service_unavailable", "Servis je privremeno nedostupan.")


@jwt.token_in_blocklist_loader
def _check_blacklist(jwt_header, jwt_payload) -> bool:
    # Flask-JWT-Extended ovo poziva za svaki zahtev sa tokenom
    return token_is_revoked(jwt_payload["jti"])


# ---------- trenutni korisnik i uloge ----------

def load_user(user_id: int) -> User | None:
    return db.session.get(User, user_id)


def current_user() -> User:
    """Prijavljeni korisnik, učitan iz baze (uloga je uvek aktuelna)."""
    user = load_user(int(get_jwt_identity()))
    if user is None:
        raise ApiError(401, "user_not_found", "Nalog više ne postoji. Prijavite se ponovo.")
    return user


def role_required(*roles: Role):
    """Ruta traži prijavu; ako su navedene uloge, korisnik mora imati jednu od njih."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = current_user()
            if roles and user.role not in roles:
                raise ApiError(403, "forbidden", "Nemate pravo na ovu akciju.")
            return view(*args, **kwargs)

        return wrapper

    return decorator
