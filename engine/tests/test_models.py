"""Provere modela koje ne traže pokrenutu bazu."""
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import CreateTable

from app.extensions import db
from app.models import User

EXPECTED_TABLES = {
    "users", "role_requests", "trails", "trail_steps", "ratings", "favorites",
    "follows", "comments", "hike_logs", "notifications", "images", "reports",
}


def test_all_tables_are_defined():
    configure_mappers()
    assert set(db.metadata.tables) == EXPECTED_TABLES


def test_tables_compile_for_postgresql():
    for table in db.metadata.sorted_tables:
        str(CreateTable(table).compile(dialect=postgresql.dialect()))


def test_password_is_hashed():
    user = User()
    user.set_password("tajna-lozinka")

    assert user.password_hash != "tajna-lozinka"
    assert user.check_password("tajna-lozinka")
    assert not user.check_password("pogresna")


def test_email_is_normalized():
    assert User(email="  Pera@Example.COM ").email == "pera@example.com"
