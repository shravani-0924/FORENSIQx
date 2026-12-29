"""Privacy Guardian APIs: PII scanning and non-destructive redacted copy creation."""

from __future__ import annotations

from flask import Blueprint, request
from marshmallow import RAISE, Schema, ValidationError as MarshmallowValidationError, fields

from app.errors import NotFoundError, ValidationError
from app.extensions import db
from app.models.analysis import ForensicAnalysisResult
from app.models.evidence import EvidenceRecord
from app.services.analysis_service import read_working_evidence_text
from app.services.audit_service import record_audit_event
from app.services.privacy_service import create_redacted_copy, scan_text_for_pii
from app.services.rbac import authorize_case_access, get_authenticated_user, require_auth, require_roles
from app.utils.responses import success_response

privacy_bp = Blueprint("privacy", __name__)


def _load_json(schema: Schema) -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    try:
        return schema.load(payload)
    except MarshmallowValidationError as exc:
        raise ValidationError("Invalid request payload.", details=exc.messages) from exc


class PrivacyScanSchema(Schema):
    class Meta:
        unknown = RAISE

    case_id = fields.UUID(required=True)
    evidence_id = fields.UUID(required=False, load_default=None, allow_none=True)
    text = fields.String(required=False, load_default=None, allow_none=True)


class PrivacyRedactSchema(Schema):
    class Meta:
        unknown = RAISE

    evidence_id = fields.UUID(required=True)
    categories = fields.List(fields.String(), required=False, load_default=None, allow_none=True)


@privacy_bp.post("/privacy/scan")
@require_auth
def privacy_scan():
    """Scan case evidence working copies or supplied text for sensitive PII."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(PrivacyScanSchema())
    case = authorize_case_access(user, data["case_id"], require_write=False)

    evidence_id = data.get("evidence_id")
    raw_text = data.get("text")
    refs: list[dict[str, str]] = []
    combined_chunks: list[str] = []

    if evidence_id:
        evd = db.session.get(EvidenceRecord, evidence_id)
        if not evd or evd.case_id != case.id:
            raise NotFoundError("Evidence record not found in this case.")
        text, _note = read_working_evidence_text(evd)
        combined_chunks.append(text)
        refs.append({"evidence_id": str(evd.id), "filename": evd.original_filename})
    elif raw_text:
        combined_chunks.append(raw_text)
    else:
        for evd in db.session.query(EvidenceRecord).filter_by(case_id=case.id).all():
            text, _note = read_working_evidence_text(evd)
            if text:
                combined_chunks.append(text)
                refs.append({"evidence_id": str(evd.id), "filename": evd.original_filename})

    scan_result = scan_text_for_pii("\n".join(combined_chunks))

    record = ForensicAnalysisResult(
        case_id=case.id,
        evidence_id=evidence_id,
        analysis_type="privacy_scan",
        result={
            "risk_level": scan_result["risk_level"],
            "total_pii_matches": scan_result["total_pii_matches"],
            "counts_by_category": scan_result["counts_by_category"],
        },
        findings=scan_result["findings"],
        evidence_references=refs,
        review_status="pending_review",
        created_by_id=user.id,
    )
    db.session.add(record)
    db.session.flush()
    record_audit_event(
        "PRIVACY_SCAN_COMPLETED",
        "forensic_analysis_result",
        user_id=user.id,
        case_id=case.id,
        entity_id=record.id,
        details={
            "risk_level": scan_result["risk_level"],
            "total_pii_matches": scan_result["total_pii_matches"],
            "counts_by_category": scan_result["counts_by_category"],
        },
    )
    db.session.commit()

    return success_response(
        data={"analysis_id": str(record.id), **scan_result},
        message="Privacy Guardian scan completed.",
    )


@privacy_bp.post("/privacy/redact")
@require_roles("admin", "lead_investigator", "investigator")
def privacy_redact():
    """Create a reviewed redacted copy in redacted/ without modifying original evidence."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(PrivacyRedactSchema())

    evd = db.session.get(EvidenceRecord, data["evidence_id"])
    if not evd:
        raise NotFoundError("Evidence record not found.")

    case = authorize_case_access(user, evd.case_id, require_write=True)
    redaction_info = create_redacted_copy(evd, categories=data.get("categories"))

    record = ForensicAnalysisResult(
        case_id=case.id,
        evidence_id=evd.id,
        analysis_type="privacy_redaction",
        result={
            "redacted_sha256": redaction_info["redacted_sha256"],
            "total_redactions": redaction_info["total_redactions"],
            "original_modified": False,
        },
        findings=[redaction_info["redactions_applied"]],
        evidence_references=[{"evidence_id": str(evd.id), "filename": evd.original_filename}],
        review_status="pending_review",
        created_by_id=user.id,
    )
    db.session.add(record)
    db.session.flush()
    record_audit_event(
        "PRIVACY_REDACTION_CREATED",
        "evidence_record",
        user_id=user.id,
        case_id=case.id,
        entity_id=evd.id,
        details={
            "analysis_id": str(record.id),
            "redacted_sha256": redaction_info["redacted_sha256"],
            "redactions_applied": redaction_info["redactions_applied"],
            "original_modified": False,
        },
    )
    db.session.commit()

    return success_response(
        data={
            "analysis_id": str(record.id),
            **{k: v for k, v in redaction_info.items() if k != "redacted_file_reference"},
        },
        message="Redacted copy created without modifying original evidence.",
        status_code=201,
    )
