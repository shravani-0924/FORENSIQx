"""Environment-driven configuration for FORENSIQx backend."""

from __future__ import annotations

import os
import secrets
import warnings
from datetime import timedelta
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _normalize_database_url(url: str) -> str:
    """Ensure SQLAlchemy uses the psycopg v3 driver for PostgreSQL URLs."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _resolve_storage_root(raw_path: str | None) -> Path:
    candidate = Path(raw_path) if raw_path else Path("storage")
    if not candidate.is_absolute():
        candidate = BASE_DIR / candidate
    return candidate.resolve()


class BaseConfig:
    """Shared defaults for all environments. Contains no hardcoded secrets."""

    APP_NAME = "FORENSIQx"
    API_VERSION = "v1"
    API_PREFIX = "/api/v1"
    SERVICE_VERSION = "0.1.0-phase2"

    ENV_NAME = "base"
    DEBUG = False
    TESTING = False

    SECRET_KEY: str | None = os.getenv("SECRET_KEY")
    JWT_SECRET_KEY: str | None = os.getenv("JWT_SECRET_KEY")

    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        seconds=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_SECONDS", "900"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        seconds=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_SECONDS", "604800"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"
    JWT_COOKIE_SECURE = False
    JWT_COOKIE_SAMESITE = "Lax"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_DATABASE_URI: str | None = None
    SQLALCHEMY_ENGINE_OPTIONS: dict[str, Any] = {"pool_pre_ping": True}

    CORS_ORIGINS = _parse_csv(
        os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )

    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "200 per hour")
    RATELIMIT_HEADERS_ENABLED = True

    MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "25"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024

    EVIDENCE_STORAGE_ROOT = _resolve_storage_root(os.getenv("EVIDENCE_STORAGE_DIR"))
    EVIDENCE_ORIGINALS_DIR = EVIDENCE_STORAGE_ROOT / "originals"
    EVIDENCE_WORKING_DIR = EVIDENCE_STORAGE_ROOT / "working"
    EVIDENCE_REDACTED_DIR = EVIDENCE_STORAGE_ROOT / "redacted"

    ENABLE_HSTS = _parse_bool(os.getenv("ENABLE_HSTS"), default=False)
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

    AI_PROVIDER = os.getenv("AI_PROVIDER", "none").strip().lower()
    AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
    AI_MODEL = os.getenv("AI_MODEL", "").strip()

    @classmethod
    def init_runtime_config(cls) -> dict[str, Any]:
        """Resolve dynamic settings from current environment variables."""
        storage_root = _resolve_storage_root(os.getenv("EVIDENCE_STORAGE_DIR"))
        max_upload_mb = int(os.getenv("MAX_UPLOAD_SIZE_MB", "25"))
        if max_upload_mb <= 0:
            raise ValueError("MAX_UPLOAD_SIZE_MB must be a positive integer.")

        return {
            "EVIDENCE_STORAGE_ROOT": storage_root,
            "EVIDENCE_ORIGINALS_DIR": storage_root / "originals",
            "EVIDENCE_WORKING_DIR": storage_root / "working",
            "EVIDENCE_REDACTED_DIR": storage_root / "redacted",
            "MAX_UPLOAD_SIZE_MB": max_upload_mb,
            "MAX_CONTENT_LENGTH": max_upload_mb * 1024 * 1024,
            "CORS_ORIGINS": _parse_csv(
                os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
            ),
            "RATELIMIT_STORAGE_URI": os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
            "RATELIMIT_DEFAULT": os.getenv("RATELIMIT_DEFAULT", "200 per hour"),
            "ENABLE_HSTS": _parse_bool(os.getenv("ENABLE_HSTS"), default=False),
            "LOG_LEVEL": os.getenv("LOG_LEVEL", "INFO").upper(),
            "AI_PROVIDER": os.getenv("AI_PROVIDER", "none").strip().lower(),
            "AI_API_KEY": os.getenv("AI_API_KEY", "").strip(),
            "AI_MODEL": os.getenv("AI_MODEL", "").strip(),
            "JWT_ACCESS_TOKEN_EXPIRES": timedelta(
                seconds=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_SECONDS", "900"))
            ),
            "JWT_REFRESH_TOKEN_EXPIRES": timedelta(
                seconds=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_SECONDS", "604800"))
            ),
        }


class DevelopmentConfig(BaseConfig):
    """Local development configuration (PostgreSQL expected via DATABASE_URL)."""

    ENV_NAME = "development"
    DEBUG = False

    @classmethod
    def init_runtime_config(cls) -> dict[str, Any]:
        settings = super().init_runtime_config()

        secret_key = os.getenv("SECRET_KEY", "").strip()
        jwt_secret_key = os.getenv("JWT_SECRET_KEY", "").strip()
        if not secret_key:
            secret_key = secrets.token_urlsafe(48)
            warnings.warn(
                "SECRET_KEY is not set; using an ephemeral key for this process. "
                "Set SECRET_KEY in backend/.env for persistent sessions.",
                RuntimeWarning,
                stacklevel=2,
            )
        if not jwt_secret_key:
            jwt_secret_key = secrets.token_urlsafe(48)
            warnings.warn(
                "JWT_SECRET_KEY is not set; using an ephemeral key for this process. "
                "Set JWT_SECRET_KEY in backend/.env for persistent tokens.",
                RuntimeWarning,
                stacklevel=2,
            )

        raw_db_url = os.getenv("DATABASE_URL", "").strip()
        if raw_db_url:
            settings["SQLALCHEMY_DATABASE_URI"] = _normalize_database_url(raw_db_url)
        else:
            # Keep PostgreSQL as the explicit dev target rather than silently switching to SQLite.
            settings["SQLALCHEMY_DATABASE_URI"] = (
                "postgresql+psycopg://localhost:5432/forensiqx"
            )
            warnings.warn(
                "DATABASE_URL is not set; defaulting to PostgreSQL at "
                "postgresql+psycopg://localhost:5432/forensiqx.",
                RuntimeWarning,
                stacklevel=2,
            )

        settings["SECRET_KEY"] = secret_key
        settings["JWT_SECRET_KEY"] = jwt_secret_key
        settings["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "pool_pre_ping": True,
            "pool_size": 5,
            "max_overflow": 10,
        }
        return settings


class TestingConfig(BaseConfig):
    """Automated test configuration. Uses TEST_DATABASE_URL or in-memory SQLite."""

    ENV_NAME = "testing"
    TESTING = True
    DEBUG = False
    RATELIMIT_ENABLED = False

    @classmethod
    def init_runtime_config(cls) -> dict[str, Any]:
        settings = super().init_runtime_config()
        test_db_url = os.getenv("TEST_DATABASE_URL", "").strip()
        if test_db_url:
            db_uri = _normalize_database_url(test_db_url)
            engine_options: dict[str, Any] = {"pool_pre_ping": True}
        else:
            db_uri = "sqlite:///:memory:"
            engine_options = {"pool_pre_ping": True}

        settings["SECRET_KEY"] = os.getenv("SECRET_KEY") or secrets.token_urlsafe(32)
        settings["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32)
        settings["SQLALCHEMY_DATABASE_URI"] = db_uri
        settings["SQLALCHEMY_ENGINE_OPTIONS"] = engine_options
        settings["RATELIMIT_ENABLED"] = False
        return settings


class ProductionConfig(BaseConfig):
    """Strict production configuration. Fails fast if required secrets/URLs are missing."""

    ENV_NAME = "production"
    DEBUG = False
    TESTING = False
    JWT_COOKIE_SECURE = True
    ENABLE_HSTS = True

    @classmethod
    def init_runtime_config(cls) -> dict[str, Any]:
        settings = super().init_runtime_config()

        missing: list[str] = []
        secret_key = os.getenv("SECRET_KEY", "").strip()
        jwt_secret_key = os.getenv("JWT_SECRET_KEY", "").strip()
        raw_db_url = os.getenv("DATABASE_URL", "").strip()

        if not secret_key:
            missing.append("SECRET_KEY")
        if not jwt_secret_key:
            missing.append("JWT_SECRET_KEY")
        if not raw_db_url:
            missing.append("DATABASE_URL")

        if missing:
            raise RuntimeError(
                "Missing required production configuration environment variables: "
                + ", ".join(missing)
            )

        if secret_key == jwt_secret_key:
            raise RuntimeError(
                "SECRET_KEY and JWT_SECRET_KEY must be distinct values in production."
            )

        if "*" in settings["CORS_ORIGINS"]:
            raise RuntimeError(
                "Wildcard '*' CORS_ORIGINS is not permitted in production."
            )

        db_uri = _normalize_database_url(raw_db_url)
        if not db_uri.startswith("postgresql+"):
            raise RuntimeError(
                "Production DATABASE_URL must use PostgreSQL."
            )

        settings["SECRET_KEY"] = secret_key
        settings["JWT_SECRET_KEY"] = jwt_secret_key
        settings["SQLALCHEMY_DATABASE_URI"] = db_uri
        settings["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "pool_pre_ping": True,
            "pool_size": 10,
            "max_overflow": 20,
        }
        settings["ENABLE_HSTS"] = _parse_bool(os.getenv("ENABLE_HSTS"), default=True)
        return settings


CONFIG_MAP: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config_class(config_name: str | None = None) -> type[BaseConfig]:
    """Return the config class matching config_name or FLASK_ENV."""
    name = (config_name or os.getenv("FLASK_ENV") or "development").strip().lower()
    if name not in CONFIG_MAP:
        valid = ", ".join(sorted(CONFIG_MAP))
        raise ValueError(f"Unknown configuration '{name}'. Expected one of: {valid}.")
    return CONFIG_MAP[name]
