"""Svaki modul ima svoj Blueprint, pa članovi tima rade u odvojenim fajlovima."""
from flask import Blueprint, Flask

from . import (admin, auth, authors, health, hikes, images, interactions,
               notifications, reports, role_requests, trails, users, weather)

MODULES = (health, auth, users, role_requests, admin, reports, trails,
           interactions, hikes, weather, authors, notifications, images)


def register_blueprints(app: Flask) -> None:
    api = Blueprint("api", __name__, url_prefix="/api")
    for module in MODULES:
        api.register_blueprint(module.bp)
    app.register_blueprint(api)
