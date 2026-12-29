"""Forensic analysis result model storing structured JSON findings."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, Float, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.extensions import db
from app.models.base import (
    JSONB_COMPAT,
    UTCDateTime,
    sql_in_clause,
    utc_now,
    validate_choice,
    validate_non_empty_string,
)

ANALYSIS_REVIEW_STATUSES = frozenset(
    {"pending_review", "approved", "rejected", "needs_more_evidence"}
)


class ForensicAnalysisResult(db.Model):
    """Structured analysis output linked to a case and optional evidence record."""

    __tablename__ = "forensic_analysis_results"
    __table_args__ = (
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name="confidence_range",
        ),
        CheckConstraint(
            f"review_status IN {sql_in_clause(sorted(ANALYSIS_REVIEW_STATUSES))}",
            name="valid_review_status",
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
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("evidence_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    analysis_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    result: Mapped[dict[str, Any]] = mapped_column(
        JSONB_COMPAT,
        nullable=False,
        default=dict,
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    findings: Mapped[list[Any]] = mapped_column(
        JSONB_COMPAT,
        nullable=False,
        default=list,
    )
    evidence_references: Mapped[list[Any]] = mapped_column(
        JSONB_COMPAT,
        nullable=False,
        default=list,
    )
    review_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_review",
        index=True,
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        index=True,
    )

    # Relationships
    case = relationship("InvestigationCase", back_populates="analysis_results")
    evidence = relationship("EvidenceRecord", back_populates="analysis_results")
    created_by = relationship(
        "User",
        back_populates="analysis_results",
        foreign_keys=[created_by_id],
    )

    @validates("analysis_type")
    def _validate_analysis_type(self, _key: str, value: str) -> str:
        return validate_non_empty_string("analysis_type", value, max_length=64).lower()

    @validates("confidence")
    def _validate_confidence(self, _key: str, value: float | None) -> float | None:
        if value is None:
            return None
        numeric = float(value)
        if not (0.0 <= numeric <= 1.0):
            raise ValueError("confidence must be between 0.0 and 1.0.")
        return numeric

    @validates("review_status")
    def _validate_review_status(self, _key: str, value: str) -> str:
        return validate_choice("review_status", value, ANALYSIS_REVIEW_STATUSES)

    @validates("result")
    def _validate_result(self, _key: str, value: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError("result must be a JSON object (dict).")
        return value

    @validates("findings")
    def _validate_findings(self, _key: str, value: list[Any]) -> list[Any]:
        if not isinstance(value, list):
            raise ValueError("findings must be a JSON array (list).")
        return value

    @validates("evidence_references")
    def _validate_evidence_references(self, _key: str, value: list[Any]) -> list[Any]:
        if not isinstance(value, list):
            raise ValueError("evidence_references must be a JSON array (list).")
        return value

    def to_dict(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "case_id": str(self.case_id),
            "evidence_id": str(self.evidence_id) if self.evidence_id else None,
            "analysis_type": self.analysis_type,
            "result": self.result,
            "confidence": self.confidence,
            "findings": self.findings,
            "evidence_references": self.evidence_references,
            "review_status": self.review_status,
            "created_by_id": str(self.created_by_id),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f"<ForensicAnalysisResult id={self.id} type={self.analysis_type!r}>"
