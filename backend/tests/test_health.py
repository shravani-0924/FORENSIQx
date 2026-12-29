"""Phase 2 foundation tests: health, config safety, security headers, errors, logging."""

from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db
from app.logging_config import redact_sensitive_mapping, redact_sensitive_text


def test_health_liveness(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["data"]["service"] == "FORENSIQx"
    assert body["data"]["status"] == "alive"
    assert body["data"]["environment"] == "testing"
    assert body["meta"]["request_id"]
    assert body["meta"]["timestamp_utc"].endswith("Z")


def test_health_readiness_ok(client):
    resp = client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["data"]["status"] == "ready"
    assert body["data"]["checks"]["database"]["status"] == "ok"
    assert body["data"]["checks"]["storage"]["status"] == "ok"
    assert body["data"]["checks"]["ai_service"]["status"] == "not_configured"


def test_health_readiness_degraded_on_db_error(app, client, monkeypatch):
    def _boom(*_args, **_kwargs):
        raise RuntimeError("db offline")

    with app.app_context():
        monkeypatch.setattr(db.session, "execute", _boom)
        resp = client.get("/api/v1/health/ready")

    assert resp.status_code == 503
    body = resp.get_json()
    assert body["data"]["status"] == "degraded"
    assert body["data"]["checks"]["database"]["status"] == "unavailable"


def test_security_headers_and_request_id(client):
    resp = client.get("/api/v1/health", headers={"X-Request-ID": "req-abc-123"})
    assert resp.headers["X-Request-ID"] == "req-abc-123"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "no-referrer"
    assert "no-store" in resp.headers["Cache-Control"]
    assert resp.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"


def test_invalid_request_id_is_replaced(client):
    resp = client.get("/api/v1/health", headers={"X-Request-ID": "bad id!!<script>"})
    assert resp.headers["X-Request-ID"] != "bad id!!<script>"
    assert len(resp.headers["X-Request-ID"]) == 32

    too_long = "a" * 65
    resp_long = client.get("/api/v1/health", headers={"X-Request-ID": too_long})
    assert resp_long.headers["X-Request-ID"] != too_long
    assert len(resp_long.headers["X-Request-ID"]) == 32


def test_not_found_returns_standard_json_error(client):
    resp = client.get("/api/v1/does-not-exist")
    assert resp.status_code == 404
    body = resp.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["meta"]["request_id"]


def test_method_not_allowed_returns_standard_json_error(client):
    resp = client.post("/api/v1/health")
    assert resp.status_code == 405
    body = resp.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_cors_allows_configured_origin(client):
    resp = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"


def test_production_config_rejects_missing_secrets(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="Missing required production configuration"):
        create_app("production")


def test_production_config_rejects_identical_keys(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "same-value-1")
    monkeypatch.setenv("JWT_SECRET_KEY", "same-value-1")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/forensiqx")
    with pytest.raises(RuntimeError, match="must be distinct"):
        create_app("production")


def test_production_config_rejects_sqlite(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "unique-secret-key-alpha")
    monkeypatch.setenv("JWT_SECRET_KEY", "unique-jwt-secret-beta")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///local.db")
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        create_app("production")


def test_production_config_rejects_wildcard_cors(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "unique-secret-key-alpha")
    monkeypatch.setenv("JWT_SECRET_KEY", "unique-jwt-secret-beta")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/forensiqx")
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(RuntimeError, match="Wildcard"):
        create_app("production")


def test_storage_directories_created(app):
    assert app.config["EVIDENCE_ORIGINALS_DIR"].is_dir()
    assert app.config["EVIDENCE_WORKING_DIR"].is_dir()
    assert app.config["EVIDENCE_REDACTED_DIR"].is_dir()


def test_log_redaction_strips_secrets():
    text = "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def password=mysecret handover_code=XYZ123"
    cleaned = redact_sensitive_text(text)
    assert "eyJhbGciOiJIUzI1NiJ9" not in cleaned
    assert "mysecret" not in cleaned
    assert "XYZ123" not in cleaned

    mapping = redact_sensitive_mapping(
        {
            "username": "inv-001",
            "password": "secret",
            "nested": {"api_key": "sk-123", "case_id": "CASE-01"},
        }
    )
    assert mapping["username"] == "inv-001"
    assert mapping["password"] == "[REDACTED]"
    assert mapping["nested"]["api_key"] == "[REDACTED]"
    assert mapping["nested"]["case_id"] == "CASE-01"
