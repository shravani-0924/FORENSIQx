"""Standardized JSON response helpers for FORENSIQx REST APIs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask import g, has_request_context, jsonify


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def get_request_id() -> str | None:
    if has_request_context():
        return getattr(g, "request_id", None)
    return None


def success_response(
    data: Any = None,
    message: str = "OK",
    status_code: int = 200,
    meta: dict[str, Any] | None = None,
):
    """Build a consistent success JSON envelope."""
    payload: dict[str, Any] = {
        "success": True,
        "message": message,
        "data": data,
        "meta": {
            "timestamp_utc": utc_now_iso(),
            "request_id": get_request_id(),
            **(meta or {}),
        },
    }
    return jsonify(payload), status_code


def error_response(
    code: str,
    message: str,
    status_code: int = 400,
    details: Any = None,
):
    """Build a consistent error JSON envelope without leaking internals."""
    error_body: dict[str, Any] = {
        "code": code,
        "message": message,
    }
    if details is not None:
        error_body["details"] = details

    payload: dict[str, Any] = {
        "success": False,
        "error": error_body,
        "meta": {
            "timestamp_utc": utc_now_iso(),
            "request_id": get_request_id(),
        },
    }
    return jsonify(payload), status_code
