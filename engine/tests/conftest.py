"""Zajednički lažni objekti za sve testove.

Svaki zahtev sa tokenom proverava crnu listu u Redis-u (services/auth.py), pa ovde
Redis za taj modul uvek zamenjujemo lažnim. Tako nijedan test ne zove pravi Redis.
"""
import pytest

from app.services import auth as auth_service


class FakeAuthRedis:
    """Redis u memoriji sa ručnim satom (now), da se istek proverava bez čekanja."""

    def __init__(self):
        self.now = 0.0
        self.values = {}   # ključ -> vrednost
        self.expires = {}  # ključ -> trenutak isteka

    def _alive(self, key):
        if key in self.expires and self.expires[key] <= self.now:
            self.values.pop(key, None)
            self.expires.pop(key, None)
        return key in self.values

    def get(self, key):
        return self.values.get(key) if self._alive(key) else None

    def set(self, key, value, ex=None):
        self.values[key] = value
        if ex is not None:
            self.expires[key] = self.now + ex
        else:
            self.expires.pop(key, None)

    def incr(self, key):
        value = int(self.get(key) or 0) + 1
        self.values[key] = str(value)
        return value

    def expire(self, key, seconds):
        if self._alive(key):
            self.expires[key] = self.now + seconds

    def ttl(self, key):
        if not self._alive(key):
            return -2
        if key not in self.expires:
            return -1
        return int(self.expires[key] - self.now)

    def exists(self, key):
        return 1 if self._alive(key) else 0

    def delete(self, *keys):
        for key in keys:
            self.values.pop(key, None)
            self.expires.pop(key, None)


@pytest.fixture(autouse=True)
def auth_redis(monkeypatch):
    fake = FakeAuthRedis()
    monkeypatch.setattr(auth_service, "get_redis", lambda: fake)
    return fake
