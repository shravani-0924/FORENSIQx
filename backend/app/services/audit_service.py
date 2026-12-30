"""Reusable audit logging service for security and forensic actions."""

from __future__ import annotations

import uuid
from typing import Any

from flask import has_request_context, request

from app.extensions import db
from app.models.audit_log import AuditLog


def _parse_uuid(value: uuid.UUID | str | None) -> uuid.UUID | None:
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


def record_audit_event(
    action: str,
    entity_type: str,
    *,
    user_id: uuid.UUID | str | None = None,
    case_id: uuid.UUID | str | None = None,
    entity_id: uuid.UUID | str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Create and stage an AuditLog row in the current SQLAlchemy session.

    Callers are responsible for committing the transaction (so audit logs commit
    atomically with the action they describe). Sensitive fields inside `details`
    are automatically redacted by the AuditLog model validator.
    """
    resolved_ip = ip_address
    if resolved_ip is None and has_request_context():
        resolved_ip = request.remote_addr

    entry = AuditLog(
        user_id=_parse_uuid(user_id),
        case_id=_parse_uuid(case_id),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details or {},
        ip_address=resolved_ip,
    )
    db.session.add(entry)
    return entry
