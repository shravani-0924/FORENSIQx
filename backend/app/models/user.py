"""User account model for FORENSIQx."""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.base import (
    TimestampMixin,
    UTCDateTime,
    sql_in_clause,
    validate_choice,
    validate_non_empty_string,
)

USER_ROLES = frozenset(
    {"admin", "lead_investigator", "investigator", "reviewer", "viewer"}
)
ACCOUNT_STATUSES = frozenset(
    {"active", "inactive", "locked", "suspended", "pending_verification"}
)

MIN_PASSWORD_LENGTH = 8
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class User(TimestampMixin, db.Model):
    """Registered investigator, reviewer, administrator, or authorized user."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            f"role IN {sql_in_clause(sorted(USER_ROLES))}",
            name="valid_role",
        ),
        CheckConstraint(
            f"account_status IN {sql_in_clause(sorted(ACCOUNT_STATUSES))}",
            name="valid_account_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="investigator",
        index=True,
    )
    account_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        index=True,
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )

    # Relationships
    created_cases = relationship(
        "InvestigationCase",
        back_populates="creator",
        foreign_keys="InvestigationCase.created_by_id",
        lazy="selectin",
    )
    assigned_cases = relationship(
        "InvestigationCase",
        back_populates="assigned_investigator",
        foreign_keys="InvestigationCase.assigned_investigator_id",
        lazy="selectin",
    )
    uploaded_evidence = relationship(
        "EvidenceRecord",
        back_populates="uploaded_by",
        foreign_keys="EvidenceRecord.uploaded_by_id",
        lazy="selectin",
    )
    analysis_results = relationship(
        "ForensicAnalysisResult",
        back_populates="created_by",
        foreign_keys="ForensicAnalysisResult.created_by_id",
        lazy="selectin",
    )
    generated_reports = relationship(
        "GeneratedReport",
        back_populates="generated_by",
        foreign_keys="GeneratedReport.generated_by_id",
        lazy="selectin",
    )
    audit_logs = relationship(
        "AuditLog",
        back_populates="user",
        foreign_keys="AuditLog.user_id",
        lazy="selectin",
    )

    @validates("name")
    def _validate_name(self, _key: str, value: str) -> str:
        return validate_non_empty_string("name", value, max_length=120)

    @validates("email")
    def _validate_email(self, _key: str, value: str) -> str:
        cleaned = validate_non_empty_string("email", value, max_length=255).lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Invalid email format.")
        return cleaned

    @validates("password_hash")
    def _validate_password_hash(self, _key: str, value: str) -> str:
        return validate_non_empty_string("password_hash", value, max_length=255)

    @validates("role")
    def _validate_role(self, _key: str, value: str) -> str:
        return validate_choice("role", value, USER_ROLES)

    @validates("account_status")
    def _validate_account_status(self, _key: str, value: str) -> str:
        return validate_choice("account_status", value, ACCOUNT_STATUSES)

    def set_password(self, raw_password: str) -> None:
        """Hash and store a password using memory-hard scrypt hashing."""
        if not isinstance(raw_password, str) or len(raw_password) < MIN_PASSWORD_LENGTH:
            raise ValueError(
                f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
            )
        self.password_hash = generate_password_hash(raw_password, method="scrypt")

    def check_password(self, raw_password: str) -> bool:
        """Verify a candidate password against the stored hash."""
        if not isinstance(raw_password, str) or not self.password_hash:
            return False
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> dict[str, object]:
        """Serialize safe public fields only (never includes password_hash)."""
        return {
            "id": str(self.id),
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "account_status": self.account_status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} role={self.role!r}>"
