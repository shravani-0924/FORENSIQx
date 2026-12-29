"""Evidence record model preserving original metadata and SHA-256 hash."""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    String,
    Uuid,
)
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

EVIDENCE_STATUSES = frozenset(
    {
        "ingested",
        "verified",
        "processing",
        "analyzed",
        "mismatch_detected",
        "quarantined",
        "archived",
    }
)
METADATA_EXTRACTION_STATUSES = frozenset(
    {"extracted", "partial", "not_supported", "failed"}
)
INTEGRITY_STATUSES = frozenset(
    {"MATCH", "MISMATCH", "FILE_MISSING", "VERIFICATION_ERROR"}
)
SHA256_REGEX = re.compile(r"^[0-9a-f]{64}$")


class EvidenceRecord(db.Model):
    """Metadata and integrity hash for an uploaded forensic evidence file."""

    __tablename__ = "evidence_records"
    __table_args__ = (
        CheckConstraint("file_size >= 0", name="non_negative_file_size"),
        CheckConstraint("length(sha256_hash) = 64", name="sha256_length"),
        CheckConstraint(
            f"status IN {sql_in_clause(sorted(EVIDENCE_STATUSES))}",
            name="valid_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("investigation_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )
    file_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    mime_type: Mapped[str] = mapped_column(String(127), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="ingested",
        index=True,
    )
    is_original_immutable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    # Relationships
    case = relationship("InvestigationCase", back_populates="evidence_records")
    uploaded_by = relationship(
        "User",
        back_populates="uploaded_evidence",
        foreign_keys=[uploaded_by_id],
    )
    analysis_results = relationship(
        "ForensicAnalysisResult",
        back_populates="evidence",
        lazy="selectin",
    )

    @validates("original_filename")
    def _validate_original_filename(self, _key: str, value: str) -> str:
        return validate_non_empty_string("original_filename", value, max_length=255)

    @validates("stored_filename")
    def _validate_stored_filename(self, _key: str, value: str) -> str:
        return validate_non_empty_string("stored_filename", value, max_length=255)

    @validates("file_type")
    def _validate_file_type(self, _key: str, value: str) -> str:
        return validate_non_empty_string("file_type", value, max_length=32).lower()

    @validates("mime_type")
    def _validate_mime_type(self, _key: str, value: str) -> str:
        return validate_non_empty_string("mime_type", value, max_length=127).lower()

    @validates("file_size")
    def _validate_file_size(self, _key: str, value: int) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError("file_size must be a non-negative integer.")
        return value

    @validates("sha256_hash")
    def _validate_sha256(self, _key: str, value: str) -> str:
        cleaned = validate_non_empty_string("sha256_hash", value, max_length=64).lower()
        if not SHA256_REGEX.match(cleaned):
            raise ValueError("sha256_hash must be a 64-character hexadecimal SHA-256 digest.")
        return cleaned

    @validates("storage_path")
    def _validate_storage_path(self, _key: str, value: str) -> str:
        return validate_non_empty_string("storage_path", value, max_length=512)

    @validates("status")
    def _validate_status(self, _key: str, value: str) -> str:
        return validate_choice("status", value, EVIDENCE_STATUSES)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "case_id": str(self.case_id),
            "uploaded_by_id": str(self.uploaded_by_id),
            "original_filename": self.original_filename,
            "stored_filename": self.stored_filename,
            "file_type": self.file_type,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "sha256_hash": self.sha256_hash,
            "storage_path": self.storage_path,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
            "status": self.status,
            "is_original_immutable": self.is_original_immutable,
        }

    def to_public_dict(self) -> dict[str, object]:
        """Serialize evidence metadata for API responses without internal paths."""
        return {
            "id": str(self.id),
            "case_id": str(self.case_id),
            "uploaded_by_id": str(self.uploaded_by_id),
            "original_filename": self.original_filename,
            "file_type": self.file_type,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "sha256_hash": self.sha256_hash,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
            "status": self.status,
            "is_original_immutable": self.is_original_immutable,
        }

    def __repr__(self) -> str:
        return f"<EvidenceRecord id={self.id} file={self.original_filename!r}>"


class EvidenceMetadata(db.Model):
    """Safely extracted read-only metadata linked 1:1 to an EvidenceRecord."""

    __tablename__ = "evidence_metadata"
    __table_args__ = (
        CheckConstraint(
            f"extraction_status IN {sql_in_clause(sorted(METADATA_EXTRACTION_STATUSES))}",
            name="valid_extraction_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("evidence_records.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    extracted_metadata: Mapped[dict[str, object]] = mapped_column(
        JSONB_COMPAT,
        nullable=False,
        default=dict,
    )
    extraction_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="not_supported",
    )
    extraction_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    extracted_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
    )

    evidence = relationship(
        "EvidenceRecord",
        backref=db.backref("metadata_record", uselist=False, cascade="all, delete-orphan"),
    )

    @validates("extraction_status")
    def _validate_extraction_status(self, _key: str, value: str) -> str:
        return validate_choice("extraction_status", value, METADATA_EXTRACTION_STATUSES)

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.extraction_status,
            "note": self.extraction_note,
            "details": self.extracted_metadata,
            "extracted_at": self.extracted_at.isoformat() if self.extracted_at else None,
        }


class EvidenceIntegrityCheck(db.Model):
    """Traceable Digital Evidence DNA SHA-256 comparison history record."""

    __tablename__ = "evidence_integrity_checks"
    __table_args__ = (
        CheckConstraint(
            f"status IN {sql_in_clause(sorted(INTEGRITY_STATUSES))}",
            name="valid_integrity_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("evidence_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    checked_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    original_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    current_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    note: Mapped[str | None] = mapped_column(String(512), nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        index=True,
    )

    evidence = relationship(
        "EvidenceRecord",
        backref=db.backref("integrity_checks", lazy="selectin", cascade="all, delete-orphan"),
    )

    @validates("status")
    def _validate_status(self, _key: str, value: str) -> str:
        if value not in INTEGRITY_STATUSES:
            opts = ", ".join(sorted(INTEGRITY_STATUSES))
            raise ValueError(f"Invalid integrity status '{value}'. Expected one of: {opts}.")
        return value

    def to_dict(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "evidence_id": str(self.evidence_id),
            "checked_by_id": str(self.checked_by_id) if self.checked_by_id else None,
            "original_hash": self.original_hash,
            "current_hash": self.current_hash,
            "integrity_status": self.status,
            "note": self.note,
            "checked_at_utc": self.checked_at.isoformat() if self.checked_at else None,
        }
