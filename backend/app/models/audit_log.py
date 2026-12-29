"""Audit log model with automatic redaction of sensitive values."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.extensions import db
from app.logging_config import (
    REDACTED_VALUE,
    SENSITIVE_KEY_PATTERN,
    redact_sensitive_text,
)
from app.models.base import (
    JSONB_COMPAT,
    UTCDateTime,
    utc_now,
    validate_non_empty_string,
    validate_optional_string,
)


def _sanitize_audit_value(value: Any) -> Any:
    """Recursively redact secrets, tokens, OTPs, and passwords in audit details."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if SENSITIVE_KEY_PATTERN.search(str(key)):
                cleaned[str(key)] = REDACTED_VALUE
            else:
                cleaned[str(key)] = _sanitize_audit_value(item)
        return cleaned
    if isinstance(value, list):
        return [_sanitize_audit_value(item) for item in value]
    if isinstance(value, str):
        return redact_sensitive_text(value)
    return value


class AuditLog(db.Model):
    """Immutable-style traceable record of security and forensic actions."""

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("investigation_cases.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB_COMPAT,
        nullable=False,
        default=dict,
    )
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        index=True,
    )

    # Relationships
    user = relationship(
        "User",
        back_populates="audit_logs",
        foreign_keys=[user_id],
    )
    case = relationship(
        "InvestigationCase",
        back_populates="audit_logs",
        foreign_keys=[case_id],
    )

    @validates("action")
    def _validate_action(self, _key: str, value: str) -> str:
        return validate_non_empty_string("action", value, max_length=100)

    @validates("entity_type")
    def _validate_entity_type(self, _key: str, value: str) -> str:
        return validate_non_empty_string("entity_type", value, max_length=64)

    @validates("entity_id")
    def _validate_entity_id(self, _key: str, value: str | None) -> str | None:
        return validate_optional_string("entity_id", value, max_length=64)

    @validates("ip_address")
    def _validate_ip_address(self, _key: str, value: str | None) -> str | None:
        return validate_optional_string("ip_address", value, max_length=45)

    @validates("details")
    def _validate_details(self, _key: str, value: dict[str, Any]) -> dict[str, Any]:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise ValueError("details must be a JSON object (dict).")
        return _sanitize_audit_value(value)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "user_id": str(self.user_id) if self.user_id else None,
            "case_id": str(self.case_id) if self.case_id else None,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "details": self.details,
            "ip_address": self.ip_address,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }

    def __repr__(self) -> str:
        return f"<AuditLog id={self.id} action={self.action!r} entity={self.entity_type!r}>"
