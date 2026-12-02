from flask import Flask

from .api import register_blueprints
from .config import Config, check_required
from .errors import register_error_handlers
from .extensions import cors, db, init_redis, jwt, migrate, socketio


def create_app(overrides: dict | None = None) -> Flask:
    """Pravi i podešava Flask aplikaciju.

    overrides: vrednosti koje menjaju konfiguraciju (koriste ih testovi).
    """
    app = Flask(__name__)
    app.config.from_object(Config())
    if overrides:
        app.config.update(overrides)
    check_required(app.config)

    db.init_app(app)
    from . import models  # noqa: F401  (da migracije vide sve modele)
    migrate.init_app(app, db)
    jwt.init_app(app)
    init_redis(app)
    cors.init_app(app, resources={r"/api/*": {"origins": [app.config["CLIENT_URL"]]}})
    socketio.init_app(
        app,
        async_mode=app.config["SOCKETIO_ASYNC_MODE"],
        cors_allowed_origins=[app.config["CLIENT_URL"]],
        message_queue=app.config["SOCKETIO_MESSAGE_QUEUE"],
    )

    from . import sockets  # noqa: F401  (registruje Socket.IO događaje)

    register_error_handlers(app)
    register_blueprints(app)
    return app
