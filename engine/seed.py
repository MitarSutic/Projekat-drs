"""Pravi prvog administratora. Bezbedno je pokrenuti više puta."""
import os
import sys
from datetime import date

from app import create_app
from app.extensions import db
from app.models import Gender, Role, User


def seed_admin() -> None:
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or len(password) < 8:
        sys.exit("U fajlu .env postavite ADMIN_EMAIL i ADMIN_PASSWORD (najmanje 8 znakova).")

    if db.session.scalar(db.select(User).filter_by(email=email)):
        print(f"Korisnik {email} već postoji, ništa nije promenjeno.")
        return

    admin = User(
        first_name="Admin",
        last_name="Sistema",
        email=email,
        birth_date=date(2000, 1, 1),
        gender=Gender.OTHER,
        country="Srbija",
        street="Trg Dositeja Obradovica",
        street_number="6",
        role=Role.ADMIN,
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    print(f"Napravljen administrator {email}.")


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        seed_admin()
