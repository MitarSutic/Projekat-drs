"""Pokretanje Engine-a za razvoj: python run.py"""
from app import create_app
from app.extensions import socketio

app = create_app()

if __name__ == "__main__":
    socketio.run(
        app,
        host=app.config["ENGINE_HOST"],
        port=app.config["ENGINE_PORT"],
        debug=app.config["DEBUG"],
        allow_unsafe_werkzeug=True,  # samo za razvoj; u Docker-u ide gunicorn
    )
