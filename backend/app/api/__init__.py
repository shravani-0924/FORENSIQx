

"""API blueprint registration for FORENSIQx."""

from __future__ import annotations

from flask import Flask

from app.api.analysis import analysis_bp
from app.api.auth import auth_bp
from app.api.cases import cases_bp
from app.api.evidence import evidence_bp
from app.api.health import health_bp
from app.api.handover import handover_bp
from app.api.privacy import privacy_bp
from app.api.reports import reports_bp


def register_blueprints(app: Flask) -> None:
    """Register REST API blueprints under the configured API prefix."""

    prefix = app.config.get("API_PREFIX", "/api/v1")

    app.register_blueprint(health_bp, url_prefix=prefix)
    app.register_blueprint(auth_bp, url_prefix=prefix)
    app.register_blueprint(cases_bp, url_prefix=prefix)
    app.register_blueprint(evidence_bp, url_prefix=prefix)
    app.register_blueprint(analysis_bp, url_prefix=prefix)
    app.register_blueprint(privacy_bp, url_prefix=prefix)
    app.register_blueprint(reports_bp, url_prefix=prefix)

    # Phase 8: Secure One-Click Case Handover
    app.register_blueprint(
        handover_bp,
        url_prefix=f"{prefix}/handover"
    )
