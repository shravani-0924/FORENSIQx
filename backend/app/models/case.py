"""Investigation case model for FORENSIQx."""

from __future__ import annotations

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.extensions import db
from app.models.base import (
    TimestampMixin,
    sql_in_clause,
    validate_choice,
    validate_non_empty_string,
    validate_optional_string,
)

CASE_STATUSES = frozenset(
    {"open", "in_progress", "under_review", "pending_handover", "closed", "archived"}
)
CASE_PRIORITIES = frozenset({"low", "medium", "high", "critical"})


class InvestigationCase(TimestampMixin, db.Model):
    """Digital forensic investigation case."""

    __tablename__ = "investigation_cases"
    __table_args__ = (
        CheckConstraint(
            f"status IN {sql_in_clause(sorted(CASE_STATUSES))}",
            name="valid_status",
        ),
        CheckConstraint(
            f"priority IN {sql_in_clause(sorted(CASE_PRIORITIES))}",
            name="valid_priority",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    case_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="open",
        index=True,
    )
    priority: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="medium",
        index=True,
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_investigator_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Relationships
    creator = relationship(
        "User",
        back_populates="created_cases",
        foreign_keys=[created_by_id],
    )
    assigned_investigator = relationship(
        "User",
        back_populates="assigned_cases",
        foreign_keys=[assigned_investigator_id],
    )
    evidence_records = relationship(
        "EvidenceRecord",
        back_populates="case",
        lazy="selectin",
    )
    analysis_results = relationship(
        "ForensicAnalysisResult",
        back_populates="case",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    reports = relationship(
        "GeneratedReport",
        back_populates="case",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    audit_logs = relationship(
        "AuditLog",
        back_populates="case",
        lazy="selectin",
    )

    @validates("case_number")
    def _validate_case_number(self, _key: str, value: str) -> str:
        return validate_non_empty_string("case_number", value, max_length=64).upper()

    @validates("title")
    def _validate_title(self, _key: str, value: str) -> str:
        return validate_non_empty_string("title", value, max_length=200)

    @validates("description")
    def _validate_description(self, _key: str, value: str | None) -> str | None:
        return validate_optional_string("description", value)

    @validates("status")
    def _validate_status(self, _key: str, value: str) -> str:
        return validate_choice("status", value, CASE_STATUSES)

    @validates("priority")
    def _validate_priority(self, _key: str, value: str) -> str:
        return validate_choice("priority", value, CASE_PRIORITIES)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "case_number": self.case_number,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "created_by_id": str(self.created_by_id),
            "assigned_investigator_id": (
                str(self.assigned_investigator_id)
                if self.assigned_investigator_id
                else None
            ),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<InvestigationCase id={self.id} case_number={self.case_number!r}>"
