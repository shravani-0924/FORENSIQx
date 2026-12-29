"""Liveness and readiness endpoints for FORENSIQx backend."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Blueprint, current_app
from sqlalchemy import text

from app.extensions import db
from app.utils.responses import success_response

health_bp = Blueprint("health", __name__)


def _check_database() -> dict[str, str]:
    """Execute a lightweight SELECT 1 check against the configured database."""
    try:
        db.session.execute(text("SELECT 1"))
        return {"status": "ok", "dialect": db.engine.dialect.name}
    except Exception as exc:
        current_app.logger.warning("Database readiness check failed: %s", type(exc).__name__)
        return {"status": "unavailable", "reason": type(exc).__name__}
    finally:
        db.session.remove()


def _check_storage() -> dict[str, object]:
    """Verify required evidence storage directories exist and are writable."""
    dirs = {
        "originals": Path(current_app.config["EVIDENCE_ORIGINALS_DIR"]),
        "working": Path(current_app.config["EVIDENCE_WORKING_DIR"]),
        "redacted": Path(current_app.config["EVIDENCE_REDACTED_DIR"]),
    }
    statuses: dict[str, bool] = {}
    all_ok = True
    for name, path in dirs.items():
        writable = path.is_dir() and os.access(path, os.W_OK)
        statuses[name] = writable
        if not writable:
            all_ok = False
    return {"status": "ok" if all_ok else "unavailable", "directories": statuses}


@health_bp.get("/health")
def liveness():
    """Return service liveness without asserting downstream dependencies are healthy."""
    return success_response(
        data={
            "service": current_app.config["APP_NAME"],
            "status": "alive",
            "version": current_app.config["SERVICE_VERSION"],
            "environment": current_app.config["ENV_NAME"],
            "api_version": current_app.config["API_VERSION"],
        },
        message="FORENSIQx backend is running.",
    )


@health_bp.get("/health/ready")
def readiness():
    """Check actual database and storage readiness; return 503 if any check fails."""
    db_check = _check_database()
    storage_check = _check_storage()
    ai_configured = (
        current_app.config.get("AI_PROVIDER", "none") != "none"
        and bool(current_app.config.get("AI_API_KEY"))
    )

    ready = db_check["status"] == "ok" and storage_check["status"] == "ok"
    payload = {
        "service": current_app.config["APP_NAME"],
        "status": "ready" if ready else "degraded",
        "checks": {
            "database": db_check,
            "storage": storage_check,
            "ai_service": {
                "status": "configured" if ai_configured else "not_configured",
                "provider": current_app.config.get("AI_PROVIDER", "none"),
            },
        },
    }
    status_code = 200 if ready else 503
    message = (
        "FORENSIQx backend is ready."
        if ready
        else "FORENSIQx backend is not ready; inspect failed checks."
    )
    return success_response(data=payload, message=message, status_code=status_code)
