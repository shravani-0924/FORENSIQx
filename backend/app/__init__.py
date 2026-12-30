"""FORENSIQx Flask application factory."""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from flask import Flask
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.api import register_blueprints
from app.config import BASE_DIR, get_config_class
from app.errors import register_error_handlers
from app.extensions import cors, db, jwt, limiter, migrate
from app.logging_config import configure_logging
from app.security import register_security_middleware
from app.utils.responses import error_response

_SQLITE_FK_LISTENER_REGISTERED = False


def _enable_sqlite_foreign_keys() -> None:
    """Ensure SQLite enforces foreign key constraints on every connection."""
    global _SQLITE_FK_LISTENER_REGISTERED
    if _SQLITE_FK_LISTENER_REGISTERED:
        return

    @event.listens_for(Engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        if dbapi_connection.__class__.__module__.startswith("sqlite3"):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    _SQLITE_FK_LISTENER_REGISTERED = True


def _ensure_storage_directories(app: Flask) -> None:
    """Create non-public evidence storage directories if missing."""
    for key in (
        "EVIDENCE_STORAGE_ROOT",
        "EVIDENCE_ORIGINALS_DIR",
        "EVIDENCE_WORKING_DIR",
        "EVIDENCE_REDACTED_DIR",
    ):
        directory = Path(app.config[key])
        directory.mkdir(parents=True, exist_ok=True)


def _register_jwt_error_callbacks() -> None:
    """Ensure JWT failures always use FORENSIQx's standard JSON error envelope."""

    @jwt.unauthorized_loader
    def handle_missing_token(_reason: str):
        return error_response(
            code="AUTHENTICATION_REQUIRED",
            message="Authorization token is missing.",
            status_code=401,
        )

    @jwt.invalid_token_loader
    def handle_invalid_token(_reason: str):
        return error_response(
            code="INVALID_TOKEN",
            message="Authorization token is invalid.",
            status_code=401,
        )

    @jwt.expired_token_loader
    def handle_expired_token(_jwt_header, _jwt_payload):
        return error_response(
            code="TOKEN_EXPIRED",
            message="Authorization token has expired.",
            status_code=401,
        )

    @jwt.revoked_token_loader
    def handle_revoked_token(_jwt_header, _jwt_payload):
        return error_response(
            code="TOKEN_REVOKED",
            message="Authorization token has been revoked.",
            status_code=401,
        )

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload) -> bool:
        from app.services.auth_service import is_token_revoked

        return is_token_revoked(jwt_payload.get("jti", ""))


def create_app(
    config_name: str | None = None,
    overrides: dict | None = None,
) -> Flask:
    """Create and configure a FORENSIQx Flask application instance."""
    load_dotenv(BASE_DIR / ".env", override=False)

    app = Flask(__name__)
    config_cls = get_config_class(config_name)
    app.config.from_object(config_cls)
    app.config.update(config_cls.init_runtime_config())

    if overrides:
        app.config.update(overrides)

    configure_logging(app)
    _ensure_storage_directories(app)

    # Register models for SQLAlchemy metadata and Flask-Migrate discovery.
    from app import models as _models  # noqa: F401

    _enable_sqlite_foreign_keys()

    # Bind extensions
    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    jwt.init_app(app)
    limiter.init_app(app)

    cors_origins = app.config.get("CORS_ORIGINS", [])
    cors.init_app(
        app,
        resources={
            rf"{app.config['API_PREFIX']}/*": {
                "origins": cors_origins,
                "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                "allow_headers": ["Content-Type", "Authorization", "X-Request-ID"],
                "expose_headers": ["X-Request-ID"],
                "supports_credentials": True,
            }
        },
    )

    _register_jwt_error_callbacks()
    register_security_middleware(app)
    register_error_handlers(app)
    register_blueprints(app)

    app.logger.info(
        "Initialized %s backend (env=%s, version=%s)",
        app.config["APP_NAME"],
        app.config["ENV_NAME"],
        app.config["SERVICE_VERSION"],
    )
    return app
