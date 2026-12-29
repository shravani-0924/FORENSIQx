"""Phase 4 authentication & MFA models: MFA credentials, recovery codes, revoked tokens, password resets."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.extensions import db
from app.models.base import (
    TimestampMixin,
    UTCDateTime,
    sql_in_clause,
    utc_now,
    validate_choice,
    validate_non_empty_string,
)

REVOKED_TOKEN_TYPES = frozenset({"access", "refresh", "mfa_challenge"})


class MFACredential(TimestampMixin, db.Model):
    """Per-user TOTP MFA credential with encrypted secret and replay/lockout state."""

    __tablename__ = "mfa_credentials"
    __table_args__ = (
        CheckConstraint("failed_attempts >= 0", name="non_negative_failed_attempts"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    encrypted_secret: Mapped[str] = mapped_column(String(512), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_used_step: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    user = relationship("User", backref=db.backref("mfa_credential", uselist=False))

    @validates("encrypted_secret")
    def _validate_encrypted_secret(self, _key: str, value: str) -> str:
        return validate_non_empty_string("encrypted_secret", value, max_length=512)

    @validates("failed_attempts")
    def _validate_failed_attempts(self, _key: str, value: int) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError("failed_attempts must be a non-negative integer.")
        return value

    def to_status_dict(self) -> dict[str, object]:
        """Return safe status metadata (never includes secret or ciphertext)."""
        return {
            "is_enabled": self.is_enabled,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
        }


class MFARecoveryCode(db.Model):
    """One-time hashed MFA recovery code."""

    __tablename__ = "mfa_recovery_codes"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    user = relationship("User", backref=db.backref("mfa_recovery_codes", lazy="selectin"))

    @validates("code_hash")
    def _validate_code_hash(self, _key: str, value: str) -> str:
        return validate_non_empty_string("code_hash", value, max_length=255)

    @property
    def is_used(self) -> bool:
        return self.used_at is not None


class RevokedToken(db.Model):
    """Blocklist record for revoked JWT access, refresh, and MFA challenge tokens."""

    __tablename__ = "revoked_tokens"
    __table_args__ = (
        CheckConstraint(
            f"token_type IN {sql_in_clause(sorted(REVOKED_TOKEN_TYPES))}",
            name="valid_token_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    jti: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )
    token_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        index=True,
    )
    revoked_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    @validates("jti")
    def _validate_jti(self, _key: str, value: str) -> str:
        return validate_non_empty_string("jti", value, max_length=64)

    @validates("token_type")
    def _validate_token_type(self, _key: str, value: str) -> str:
        return validate_choice("token_type", value, REVOKED_TOKEN_TYPES)


class PasswordResetToken(db.Model):
    """Hashed, time-limited, single-use password reset token."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        index=True,
    )
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    user = relationship("User", backref=db.backref("password_reset_tokens", lazy="selectin"))

    @validates("token_hash")
    def _validate_token_hash(self, _key: str, value: str) -> str:
        return validate_non_empty_string("token_hash", value, max_length=64)
