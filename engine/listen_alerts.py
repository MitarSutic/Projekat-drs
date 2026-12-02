"""Slusa Socket.IO dogadjaje kao prijavljeni korisnik i ispisuje ih (za proveru uzivo).

    python listen_alerts.py ana@example.com

Ostavite je pokrenutu u jednom prozoru, a u drugom izazovite upozorenje
(npr. `docker compose up -d worker` sa niskim STORM_WIND_KMH u .env).
Prekid: Ctrl+C.
"""
import os
import sys

import socketio
from flask_jwt_extended import create_access_token

from app import create_app
from app.extensions import db
from app.models import User


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Upotreba: python listen_alerts.py <email korisnika>")

    app = create_app()
    with app.app_context():
        user = db.session.scalar(db.select(User).filter_by(email=sys.argv[1].strip().lower()))
        if user is None:
            sys.exit("Korisnik ne postoji. Pokrenuli ste seed_demo.py?")
        token = create_access_token(identity=str(user.id))
        url = os.getenv("LISTEN_URL", f"http://127.0.0.1:{app.config['ENGINE_PORT']}")

    client = socketio.Client()

    @client.event
    def connect():
        print(f"Povezan kao {sys.argv[1]} na {url}. Cekam dogadjaje...")

    @client.on("storm:alert")
    def on_storm(data):
        print(f"\n*** storm:alert ***\n{data['trail_name']}: {data['message']}\n")

    client.connect(url, auth={"token": token}, transports=["polling", "websocket"])
    try:
        client.wait()
    except KeyboardInterrupt:
        client.disconnect()


if __name__ == "__main__":
    main()
