"""Evidence ingestion, retrieval, secure download, and Digital Evidence DNA APIs."""

from __future__ import annotations

import uuid
from pathlib import Path

from flask import Blueprint, current_app, request, send_file
from sqlalchemy import or_

from app.errors import NotFoundError, ValidationError
from app.extensions import db
from app.models.case import InvestigationCase
from app.models.evidence import (
    EvidenceIntegrityCheck,
    EvidenceMetadata,
    EvidenceRecord,
)
from app.services.audit_service import record_audit_event
from app.services.evidence_service import (
    INTEGRITY_DISCLAIMER,
    extract_metadata_safely,
    resolve_storage_path,
    safe_remove_file,
    store_evidence_files,
    validate_upload_metadata,
    verify_evidence_integrity,
)
from app.services.rbac import authorize_case_access, get_authenticated_user, require_auth, require_roles
from app.utils.responses import success_response

evidence_bp = Blueprint("evidence", __name__)


def _parse_uuid_param(raw_value: str | None, field_name: str) -> uuid.UUID:
    if not raw_value:
        raise ValidationError(f"{field_name} is required.")
    try:
        return uuid.UUID(str(raw_value).strip())
    except (ValueError, TypeError) as exc:
        raise ValidationError(f"{field_name} must be a valid UUID.") from exc


def _serialize_evidence(record: EvidenceRecord, *, include_checks: bool = False) -> dict[str, object]:
    payload = record.to_public_dict()
    if record.metadata_record:
        payload["metadata"] = record.metadata_record.to_dict()
    else:
        payload["metadata"] = None
    if include_checks:
        latest_check = (
            db.session.query(EvidenceIntegrityCheck)
            .filter_by(evidence_id=record.id)
            .order_by(EvidenceIntegrityCheck.checked_at.desc())
            .first()
        )
        payload["latest_integrity_check"] = latest_check.to_dict() if latest_check else None
    return payload


@evidence_bp.post("/evidence/upload")
@require_roles("admin", "lead_investigator", "investigator")
def upload_evidence():
    """Validate, hash (SHA-256), immutably store, and catalog uploaded evidence."""
    user = get_authenticated_user(required_purpose="access")
    case_id = _parse_uuid_param(request.form.get("case_id"), "case_id")
    case = authorize_case_access(user, case_id, require_write=True)

    file_storage = request.files.get("file")
    if not file_storage or not file_storage.filename:
        raise ValidationError("A file field is required for evidence upload.")

    upload = validate_upload_metadata(file_storage)

    original_path: Path | None = None
    working_path: Path | None = None
    try:
        original_path, working_path, file_size, sha256_hash = store_evidence_files(
            file_storage, upload
        )

        # Extract read-only metadata from the working copy (never modifying original).
        ext_status, ext_details, ext_note = extract_metadata_safely(
            working_path, upload.extension
        )

        # Store relative logical path only inside DB (never exposed in public responses).
        relative_storage_path = f"originals/{upload.stored_filename}"
        record = EvidenceRecord(
            case_id=case.id,
            uploaded_by_id=user.id,
            original_filename=upload.sanitized_original_filename,
            stored_filename=upload.stored_filename,
            file_type=upload.file_type,
            mime_type=upload.mime_type,
            file_size=file_size,
            sha256_hash=sha256_hash,
            storage_path=relative_storage_path,
            status="ingested",
            is_original_immutable=True,
        )
        db.session.add(record)
        db.session.flush()

        metadata_record = EvidenceMetadata(
            evidence_id=record.id,
            extracted_metadata=ext_details,
            extraction_status=ext_status,
            extraction_note=ext_note,
        )
        db.session.add(metadata_record)

        record_audit_event(
            "EVIDENCE_UPLOADED",
            "evidence_record",
            user_id=user.id,
            case_id=case.id,
            entity_id=record.id,
            details={
                "file_type": record.file_type,
                "file_size": record.file_size,
                "sha256_hash": record.sha256_hash,
            },
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        safe_remove_file(working_path)
        safe_remove_file(original_path)
        raise

    return success_response(
        data={
            "evidence": _serialize_evidence(record),
            "dna_disclaimer": INTEGRITY_DISCLAIMER,
        },
        message="Evidence uploaded, hashed, and preserved successfully.",
        status_code=201,
    )


@evidence_bp.get("/evidence")
@require_auth
def list_evidence():
    """List evidence records strictly scoped to cases the caller may access."""
    user = get_authenticated_user(required_purpose="access")
    case_id_param = request.args.get("case_id")

    query = db.session.query(EvidenceRecord).join(
        InvestigationCase, EvidenceRecord.case_id == InvestigationCase.id
    )
    if case_id_param:
        case_id = _parse_uuid_param(case_id_param, "case_id")
        authorize_case_access(user, case_id, require_write=False)
        query = query.filter(EvidenceRecord.case_id == case_id)
    elif user.role != "admin":
        query = query.filter(
            or_(
                InvestigationCase.created_by_id == user.id,
                InvestigationCase.assigned_investigator_id == user.id,
            )
        )

    records = query.order_by(EvidenceRecord.uploaded_at.desc()).all()
    return success_response(
        data={"evidence": [_serialize_evidence(rec) for rec in records]},
        message="Authorized evidence records retrieved.",
    )


@evidence_bp.get("/evidence/<uuid:evidence_id>")
@require_auth
def get_evidence(evidence_id: uuid.UUID):
    """Retrieve public metadata for a single authorized evidence record."""
    user = get_authenticated_user(required_purpose="access")
    record = db.session.get(EvidenceRecord, evidence_id)
    if not record:
        raise NotFoundError("Evidence record not found.")

    authorize_case_access(user, record.case_id, require_write=False)
    return success_response(
        data={"evidence": _serialize_evidence(record, include_checks=True)},
        message="Evidence record retrieved.",
    )


@evidence_bp.get("/evidence/<uuid:evidence_id>/download")
@require_auth
def download_evidence(evidence_id: uuid.UUID):
    """Stream an authorized evidence original strictly as an attachment."""
    user = get_authenticated_user(required_purpose="access")
    record = db.session.get(EvidenceRecord, evidence_id)
    if not record:
        raise NotFoundError("Evidence record not found.")

    authorize_case_access(user, record.case_id, require_write=False)

    originals_dir = Path(current_app.config["EVIDENCE_ORIGINALS_DIR"])
    target_path = resolve_storage_path(originals_dir, record.stored_filename)
    if not target_path.exists() or not target_path.is_file():
        record_audit_event(
            "EVIDENCE_DOWNLOAD_MISSING_FILE",
            "evidence_record",
            user_id=user.id,
            case_id=record.case_id,
            entity_id=record.id,
        )
        db.session.commit()
        raise NotFoundError("Original evidence file is missing from storage.")

    record_audit_event(
        "EVIDENCE_DOWNLOADED",
        "evidence_record",
        user_id=user.id,
        case_id=record.case_id,
        entity_id=record.id,
        details={"file_type": record.file_type, "file_size": record.file_size},
    )
    db.session.commit()

    response = send_file(
        target_path,
        as_attachment=True,
        download_name=record.original_filename,
        mimetype="application/octet-stream",
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@evidence_bp.get("/evidence/<uuid:evidence_id>/integrity")
@require_auth
def check_evidence_integrity(evidence_id: uuid.UUID):
    """Recalculate SHA-256 of the stored original and compare to the recorded DNA hash."""
    user = get_authenticated_user(required_purpose="access")
    record = db.session.get(EvidenceRecord, evidence_id)
    if not record:
        raise NotFoundError("Evidence record not found.")

    authorize_case_access(user, record.case_id, require_write=False)

    status, current_hash, note = verify_evidence_integrity(record)
    if status == "MATCH" and record.status == "ingested":
        record.status = "verified"
    elif status == "MISMATCH":
        record.status = "mismatch_detected"

    check = EvidenceIntegrityCheck(
        evidence_id=record.id,
        checked_by_id=user.id,
        original_hash=record.sha256_hash,
        current_hash=current_hash,
        status=status,
        note=note,
    )
    db.session.add(check)

    record_audit_event(
        "EVIDENCE_INTEGRITY_CHECKED",
        "evidence_record",
        user_id=user.id,
        case_id=record.case_id,
        entity_id=record.id,
        details={"integrity_status": status},
    )
    db.session.commit()

    return success_response(
        data={
            "evidence_id": str(record.id),
            "algorithm": "SHA-256",
            "original_hash": record.sha256_hash,
            "current_hash": current_hash,
            "integrity_status": status,
            "message": note,
            "checked_at_utc": check.checked_at.isoformat() if check.checked_at else None,
            "disclaimer": INTEGRITY_DISCLAIMER,
        },
        message=f"Evidence integrity check completed: {status}.",
    )
