"""Shared SQLAlchemy types, UTC helpers, and validation utilities."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from sqlalchemy import DateTime, JSON, TypeDecorator
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


def utc_now() -> datetime:
    """Return a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Store UTC timestamps cross-dialect and always return tz-aware UTC datetimes.

    Uses TIMESTAMP WITH TIME ZONE on PostgreSQL and ISO strings on SQLite.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if not isinstance(value, datetime):
            raise TypeError(f"Expected datetime, got {type(value).__name__}.")
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


# Native JSONB on PostgreSQL, standard JSON on SQLite (for isolated tests).
JSONB_COMPAT = JSON().with_variant(JSONB(), "postgresql")


def sql_in_clause(values: Iterable[str]) -> str:
    """Format a tuple of trusted enum literals for SQL CHECK constraints."""
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"({quoted})"


def validate_non_empty_string(field_name: str, value: str | None, *, max_length: int) -> str:
    """Trim and validate a required string field."""
    if value is None:
        raise ValueError(f"{field_name} is required.")
    cleaned = str(value).strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty.")
    if len(cleaned) > max_length:
        raise ValueError(f"{field_name} exceeds maximum length of {max_length} characters.")
    return cleaned


def validate_optional_string(
    field_name: str, value: str | None, *, max_length: int | None = None
) -> str | None:
    """Trim and validate an optional string field."""
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned:
        return None
    if max_length is not None and len(cleaned) > max_length:
        raise ValueError(f"{field_name} exceeds maximum length of {max_length} characters.")
    return cleaned


def validate_choice(field_name: str, value: str | None, allowed: frozenset[str]) -> str:
    """Validate an enumerated string value."""
    if value is None:
        raise ValueError(f"{field_name} is required.")
    normalized = str(value).strip().lower()
    if normalized not in allowed:
        opts = ", ".join(sorted(allowed))
        raise ValueError(f"Invalid {field_name} '{normalized}'. Expected one of: {opts}.")
    return normalized


class TimestampMixin:
    """UTC creation and update timestamp columns."""

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )
