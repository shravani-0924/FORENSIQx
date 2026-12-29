"""Generated forensic report model with immutable version history support."""

from __future__ import annotations

import uuid

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.extensions import db
from app.models.base import (
    JSONB_COMPAT,
    TimestampMixin,
    UTCDateTime,
    sql_in_clause,
    utc_now,
    validate_choice,
    validate_non_empty_string,
)

SUPPORTED_REPORT_LANGUAGES = frozenset({"en", "hi", "mr"})
REPORT_STATUSES = frozenset(
    {"draft", "in_review", "approved", "finalized", "superseded", "rejected"}
)
TRUTH_CHECK_CLASSIFICATIONS = frozenset(
    {
        "supported_fact",
        "inference",
        "hypothesis",
        "unsupported_claim",
        "requires_verification",
    }
)
TRUTH_CHECK_OVERALL_STATUSES = frozenset(
    {
        "requires_review",
        "has_unsupported_claims",
        "checks_passed_pending_approval",
    }
)


class GeneratedReport(TimestampMixin, db.Model):
    """Versioned forensic report linked to a case and generating user."""

    __tablename__ = "generated_reports"
    __table_args__ = (
        CheckConstraint(
            f"language IN {sql_in_clause(sorted(SUPPORTED_REPORT_LANGUAGES))}",
            name="valid_language",
        ),
        CheckConstraint(
            f"status IN {sql_in_clause(sorted(REPORT_STATUSES))}",
            name="valid_status",
        ),
        CheckConstraint("version >= 1", name="positive_version"),
        UniqueConstraint(
            "case_id",
            "report_type",
            "language",
            "version",
            name="uq_report_case_type_lang_version",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("investigation_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_title: Mapped[str] = mapped_column(String(255), nullable=False)
    report_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="en",
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="draft",
        index=True,
    )
    parent_report_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("generated_reports.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    generated_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # Relationships
    case = relationship("InvestigationCase", back_populates="reports")
    generated_by = relationship(
        "User",
        back_populates="generated_reports",
        foreign_keys=[generated_by_id],
    )
    parent_report = relationship(
        "GeneratedReport",
        remote_side=[id],
        back_populates="child_versions",
        foreign_keys=[parent_report_id],
    )
    child_versions = relationship(
        "GeneratedReport",
        back_populates="parent_report",
        foreign_keys=[parent_report_id],
    )

    @validates("report_title")
    def _validate_report_title(self, _key: str, value: str) -> str:
        return validate_non_empty_string("report_title", value, max_length=255)

    @validates("report_type")
    def _validate_report_type(self, _key: str, value: str) -> str:
        return validate_non_empty_string("report_type", value, max_length=64).lower()

    @validates("content")
    def _validate_content(self, _key: str, value: str) -> str:
        if value is None or not str(value).strip():
            raise ValueError("content cannot be empty.")
        return str(value)

    @validates("language")
    def _validate_language(self, _key: str, value: str) -> str:
        return validate_choice("language", value, SUPPORTED_REPORT_LANGUAGES)

    @validates("version")
    def _validate_version(self, _key: str, value: int) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError("version must be a positive integer (>= 1).")
        return value

    @validates("status")
    def _validate_status(self, _key: str, value: str) -> str:
        return validate_choice("status", value, REPORT_STATUSES)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "case_id": str(self.case_id),
            "report_title": self.report_title,
            "report_type": self.report_type,
            "content": self.content,
            "language": self.language,
            "version": self.version,
            "status": self.status,
            "parent_report_id": (
                str(self.parent_report_id) if self.parent_report_id else None
            ),
            "generated_by_id": str(self.generated_by_id),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return (
            f"<GeneratedReport id={self.id} type={self.report_type!r} "
            f"lang={self.language!r} v={self.version}>"
        )


class ReportTruthCheck(db.Model):
    """Persisted statement-level truth check analysis linked to a GeneratedReport."""

    __tablename__ = "report_truth_checks"
    __table_args__ = (
        CheckConstraint(
            f"overall_status IN {sql_in_clause(sorted(TRUTH_CHECK_OVERALL_STATUSES))}",
            name="valid_overall_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("generated_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    checked_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    engine: Mapped[str] = mapped_column(String(64), nullable=False)
    ai_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    overall_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="requires_review",
        index=True,
    )
    summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB_COMPAT,
        nullable=False,
        default=dict,
    )
    statements: Mapped[list[Any]] = mapped_column(
        JSONB_COMPAT,
        nullable=False,
        default=list,
    )
    checked_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        index=True,
    )

    report = relationship(
        "GeneratedReport",
        backref=db.backref("truth_checks", lazy="selectin", cascade="all, delete-orphan"),
    )

    @validates("overall_status")
    def _validate_overall_status(self, _key: str, value: str) -> str:
        return validate_choice("overall_status", value, TRUTH_CHECK_OVERALL_STATUSES)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "report_id": str(self.report_id),
            "checked_by_id": str(self.checked_by_id) if self.checked_by_id else None,
            "engine": self.engine,
            "ai_used": self.ai_used,
            "overall_status": self.overall_status,
            "summary": self.summary,
            "statements": self.statements,
            "checked_at_utc": self.checked_at.isoformat() if self.checked_at else None,
        }
