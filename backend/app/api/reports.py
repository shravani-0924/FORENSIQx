"""AI forensic report generation, export, truth checking, translation, and diff APIs."""

from __future__ import annotations

import io
import uuid

from flask import Blueprint, request, send_file
from marshmallow import RAISE, Schema, ValidationError as MarshmallowValidationError, fields, validates
from sqlalchemy import func, or_

from app.errors import NotFoundError, ValidationError
from app.extensions import db
from app.models.analysis import ForensicAnalysisResult
from app.models.case import InvestigationCase
from app.models.evidence import EvidenceIntegrityCheck, EvidenceRecord
from app.models.report import (
    SUPPORTED_REPORT_LANGUAGES,
    GeneratedReport,
    ReportTruthCheck,
)
from app.services.audit_service import record_audit_event
from app.services.rbac import authorize_case_access, get_authenticated_user, require_auth, require_roles
from app.services.report_service import (
    build_forensic_report_content,
    compute_report_diff,
    export_report_docx,
    export_report_pdf,
    run_truth_check,
    translate_report_content,
)
from app.utils.responses import success_response

reports_bp = Blueprint("reports", __name__)


def _load_json(schema: Schema) -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    try:
        return schema.load(payload)
    except MarshmallowValidationError as exc:
        raise ValidationError("Invalid request payload.", details=exc.messages) from exc


class GenerateReportSchema(Schema):
    class Meta:
        unknown = RAISE

    case_id = fields.UUID(required=True)
    report_title = fields.String(required=False, load_default=None, allow_none=True)
    report_type = fields.String(required=False, load_default="forensic_summary")
    language = fields.String(required=False, load_default="en")
    custom_summary = fields.String(required=False, load_default=None, allow_none=True)

    @validates("language")
    def validate_language(self, value: str, **_kwargs) -> None:
        if value.strip().lower() not in SUPPORTED_REPORT_LANGUAGES:
            raise MarshmallowValidationError("Language must be one of: en, hi, mr.")


class TranslateReportSchema(Schema):
    class Meta:
        unknown = RAISE

    target_language = fields.String(required=True)

    @validates("target_language")
    def validate_target_language(self, value: str, **_kwargs) -> None:
        if value.strip().lower() not in SUPPORTED_REPORT_LANGUAGES:
            raise MarshmallowValidationError("target_language must be one of: en, hi, mr.")


class CompareReportsSchema(Schema):
    class Meta:
        unknown = RAISE

    compare_with_report_id = fields.UUID(required=False, load_default=None, allow_none=True)


def _next_report_version(case_id: uuid.UUID, report_type: str, language: str) -> tuple[int, uuid.UUID | None]:
    prev = (
        db.session.query(GeneratedReport)
        .filter_by(case_id=case_id, report_type=report_type, language=language)
        .order_by(GeneratedReport.version.desc())
        .first()
    )
    if not prev:
        return 1, None
    return prev.version + 1, prev.id


def _latest_truth_check(report_id: uuid.UUID) -> ReportTruthCheck | None:
    return (
        db.session.query(ReportTruthCheck)
        .filter_by(report_id=report_id)
        .order_by(ReportTruthCheck.checked_at.desc())
        .first()
    )


def _serialize_report(report: GeneratedReport, *, include_truth_check: bool = False) -> dict[str, object]:
    payload = report.to_dict()
    if include_truth_check:
        latest = _latest_truth_check(report.id)
        payload["latest_truth_check"] = latest.to_dict() if latest else None
    return payload


@reports_bp.post("/reports/generate")
@require_roles("admin", "lead_investigator", "investigator")
def generate_report():
    """Generate a new immutable draft forensic report version grounded in DB records."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(GenerateReportSchema())

    case_id = data["case_id"]
    case = authorize_case_access(user, case_id, require_write=True)
    report_type = data["report_type"].strip().lower()
    language = data["language"].strip().lower()
    if language != "en":
        raise ValidationError(
            "Generate the primary report in English ('en'), then use /translate for Hindi or Marathi."
        )

    evidence_records = (
        db.session.query(EvidenceRecord)
        .filter_by(case_id=case.id)
        .order_by(EvidenceRecord.uploaded_at.asc())
        .all()
    )
    analysis_results = (
        db.session.query(ForensicAnalysisResult)
        .filter_by(case_id=case.id)
        .order_by(ForensicAnalysisResult.created_at.asc())
        .all()
    )
    latest_checks: dict[str, EvidenceIntegrityCheck] = {}
    for evd in evidence_records:
        chk = (
            db.session.query(EvidenceIntegrityCheck)
            .filter_by(evidence_id=evd.id)
            .order_by(EvidenceIntegrityCheck.checked_at.desc())
            .first()
        )
        if chk:
            latest_checks[str(evd.id)] = chk

    content, ai_used, engine = build_forensic_report_content(
        case,
        evidence_records,
        analysis_results,
        latest_checks,
        custom_summary=data.get("custom_summary"),
    )

    version, parent_id = _next_report_version(case.id, report_type, language)
    title = (
        data["report_title"].strip()
        if data.get("report_title") and data["report_title"].strip()
        else f"FORENSIQx Forensic Report - {case.case_number}"
    )

    report = GeneratedReport(
        case_id=case.id,
        report_title=title[:255],
        report_type=report_type,
        content=content,
        language=language,
        version=version,
        status="draft",  # Never automatically approved.
        parent_report_id=parent_id,
        generated_by_id=user.id,
    )
    db.session.add(report)
    db.session.flush()

    record_audit_event(
        "REPORT_GENERATED",
        "generated_report",
        user_id=user.id,
        case_id=case.id,
        entity_id=report.id,
        details={
            "report_type": report.report_type,
            "version": report.version,
            "language": report.language,
            "ai_used": ai_used,
            "engine": engine,
            "evidence_count": len(evidence_records),
            "analysis_count": len(analysis_results),
        },
    )
    db.session.commit()

    return success_response(
        data={
            "report": _serialize_report(report),
            "generation_info": {
                "ai_used": ai_used,
                "engine": engine,
                "evidence_count": len(evidence_records),
                "analysis_records_used": len(analysis_results),
            },
        },
        message="Forensic report generated as draft (pending investigator review).",
        status_code=201,
    )


@reports_bp.get("/reports")
@require_auth
def list_reports():
    """List reports strictly scoped to cases the authenticated user may access."""
    user = get_authenticated_user(required_purpose="access")
    case_id_param = request.args.get("case_id")

    query = db.session.query(GeneratedReport).join(
        InvestigationCase, GeneratedReport.case_id == InvestigationCase.id
    )
    if case_id_param:
        try:
            case_id = uuid.UUID(case_id_param.strip())
        except (ValueError, TypeError) as exc:
            raise ValidationError("case_id must be a valid UUID.") from exc
        authorize_case_access(user, case_id, require_write=False)
        query = query.filter(GeneratedReport.case_id == case_id)
    elif user.role != "admin":
        query = query.filter(
            or_(
                InvestigationCase.created_by_id == user.id,
                InvestigationCase.assigned_investigator_id == user.id,
            )
        )

    reports = query.order_by(GeneratedReport.created_at.desc()).all()
    return success_response(
        data={"reports": [_serialize_report(r) for r in reports]},
        message="Authorized reports retrieved.",
    )


@reports_bp.get("/reports/<uuid:report_id>")
@require_auth
def get_report(report_id: uuid.UUID):
    """Retrieve a single report if the caller is authorized for its case."""
    user = get_authenticated_user(required_purpose="access")
    report = db.session.get(GeneratedReport, report_id)
    if not report:
        raise NotFoundError("Report not found.")

    authorize_case_access(user, report.case_id, require_write=False)
    return success_response(
        data={"report": _serialize_report(report, include_truth_check=True)},
        message="Report retrieved.",
    )


@reports_bp.get("/reports/<uuid:report_id>/download")
@require_auth
def download_report(report_id: uuid.UUID):
    """Export an authorized report as PDF or DOCX attachment."""
    user = get_authenticated_user(required_purpose="access")
    report = db.session.get(GeneratedReport, report_id)
    if not report:
        raise NotFoundError("Report not found.")

    authorize_case_access(user, report.case_id, require_write=False)

    export_format = (request.args.get("format") or "pdf").strip().lower()
    if export_format == "pdf":
        file_bytes = export_report_pdf(report)
        mimetype = "application/pdf"
        ext = "pdf"
    elif export_format == "docx":
        file_bytes = export_report_docx(report)
        mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ext = "docx"
    else:
        raise ValidationError("Unsupported export format. Use 'pdf' or 'docx'.")

    download_name = f"forensiqx_report_v{report.version}_{report.language}.{ext}"

    record_audit_event(
        "REPORT_DOWNLOADED",
        "generated_report",
        user_id=user.id,
        case_id=report.case_id,
        entity_id=report.id,
        details={"format": export_format, "version": report.version, "language": report.language},
    )
    db.session.commit()

    response = send_file(
        io.BytesIO(file_bytes),
        as_attachment=True,
        download_name=download_name,
        mimetype=mimetype,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@reports_bp.post("/reports/<uuid:report_id>/truth-check")
@require_auth
def truth_check_report(report_id: uuid.UUID):
    """Check every statement in a report against stored case evidence."""
    user = get_authenticated_user(required_purpose="access")
    report = db.session.get(GeneratedReport, report_id)
    if not report:
        raise NotFoundError("Report not found.")

    case = authorize_case_access(user, report.case_id, require_write=False)
    evidence_records = (
        db.session.query(EvidenceRecord).filter_by(case_id=case.id).all()
    )
    analysis_results = (
        db.session.query(ForensicAnalysisResult).filter_by(case_id=case.id).all()
    )

    statements, summary, overall_status, ai_used, engine = run_truth_check(
        report, case, evidence_records, analysis_results
    )

    check = ReportTruthCheck(
        report_id=report.id,
        checked_by_id=user.id,
        engine=engine,
        ai_used=ai_used,
        overall_status=overall_status,
        summary=summary,
        statements=statements,
    )
    db.session.add(check)
    db.session.flush()

    record_audit_event(
        "REPORT_TRUTH_CHECKED",
        "generated_report",
        user_id=user.id,
        case_id=case.id,
        entity_id=report.id,
        details={
            "truth_check_id": str(check.id),
            "engine": engine,
            "ai_used": ai_used,
            "overall_status": overall_status,
            "summary": summary,
        },
    )
    db.session.commit()

    return success_response(
        data={
            "truth_check": check.to_dict(),
            "report_status": report.status,
            "note": "Truth checking never automatically approves a report; investigator review is required.",
        },
        message="Report truth check completed.",
    )


@reports_bp.post("/reports/<uuid:report_id>/translate")
@require_roles("admin", "lead_investigator", "investigator")
def translate_report(report_id: uuid.UUID):
    """Translate a report into Hindi ('hi'), Marathi ('mr'), or English ('en') without altering the original."""
    user = get_authenticated_user(required_purpose="access")
    source_report = db.session.get(GeneratedReport, report_id)
    if not source_report:
        raise NotFoundError("Report not found.")

    authorize_case_access(user, source_report.case_id, require_write=True)
    data = _load_json(TranslateReportSchema())
    target_language = data["target_language"].strip().lower()

    translated_title, translated_content, missing_tokens, engine = translate_report_content(
        source_report, target_language
    )

    version, _latest_lang_parent = _next_report_version(
        source_report.case_id, source_report.report_type, target_language
    )
    translated_report = GeneratedReport(
        case_id=source_report.case_id,
        report_title=translated_title,
        report_type=source_report.report_type,
        content=translated_content,
        language=target_language,
        version=version,
        status="draft",  # Requires investigator review before finalizing.
        parent_report_id=source_report.id,
        generated_by_id=user.id,
    )
    db.session.add(translated_report)
    db.session.flush()

    record_audit_event(
        "REPORT_TRANSLATED",
        "generated_report",
        user_id=user.id,
        case_id=source_report.case_id,
        entity_id=translated_report.id,
        details={
            "source_report_id": str(source_report.id),
            "source_language": source_report.language,
            "target_language": target_language,
            "version": translated_report.version,
            "engine": engine,
            "missing_protected_tokens_count": len(missing_tokens),
        },
    )
    db.session.commit()

    return success_response(
        data={
            "original_report": source_report.to_dict(),
            "translated_report": translated_report.to_dict(),
            "preserved_tokens_check": {
                "all_preserved": len(missing_tokens) == 0,
                "missing_tokens": missing_tokens,
            },
            "engine": engine,
        },
        message="Report translated and saved as a new draft version for side-by-side review.",
        status_code=201,
    )


@reports_bp.get("/reports/<uuid:report_id>/versions")
@require_auth
def list_report_versions(report_id: uuid.UUID):
    """Return immutable version history for a report's case/type/language plus linked translations."""
    user = get_authenticated_user(required_purpose="access")
    report = db.session.get(GeneratedReport, report_id)
    if not report:
        raise NotFoundError("Report not found.")

    authorize_case_access(user, report.case_id, require_write=False)

    same_lang_versions = (
        db.session.query(GeneratedReport)
        .filter_by(
            case_id=report.case_id,
            report_type=report.report_type,
            language=report.language,
        )
        .order_by(GeneratedReport.version.asc())
        .all()
    )
    linked_translations = (
        db.session.query(GeneratedReport)
        .filter(
            GeneratedReport.case_id == report.case_id,
            GeneratedReport.report_type == report.report_type,
            GeneratedReport.language != report.language,
            GeneratedReport.parent_report_id == report.id,
        )
        .order_by(GeneratedReport.created_at.asc())
        .all()
    )

    return success_response(
        data={
            "report_id": str(report.id),
            "versions": [
                {
                    "id": str(v.id),
                    "version": v.version,
                    "language": v.language,
                    "status": v.status,
                    "parent_report_id": str(v.parent_report_id) if v.parent_report_id else None,
                    "generated_by_id": str(v.generated_by_id),
                    "created_at": v.created_at.isoformat() if v.created_at else None,
                }
                for v in same_lang_versions
            ],
            "translations": [
                {
                    "id": str(t.id),
                    "version": t.version,
                    "language": t.language,
                    "status": t.status,
                    "parent_report_id": str(t.parent_report_id) if t.parent_report_id else None,
                    "created_at": t.created_at.isoformat() if t.created_at else None,
                }
                for t in linked_translations
            ],
        },
        message="Report version history retrieved.",
    )


@reports_bp.post("/reports/<uuid:report_id>/compare")
@require_auth
def compare_reports(report_id: uuid.UUID):
    """Compare two report versions (defaults to comparing against parent_report_id)."""
    user = get_authenticated_user(required_purpose="access")
    current_report = db.session.get(GeneratedReport, report_id)
    if not current_report:
        raise NotFoundError("Report not found.")

    authorize_case_access(user, current_report.case_id, require_write=False)

    payload = request.get_json(silent=True)
    if payload is None:
        data = {"compare_with_report_id": None}
    else:
        data = _load_json(CompareReportsSchema())

    previous_id = data.get("compare_with_report_id") or current_report.parent_report_id
    if not previous_id:
        raise ValidationError(
            "No previous version specified and this report has no parent_report_id."
        )

    previous_report = db.session.get(GeneratedReport, previous_id)
    if not previous_report:
        raise NotFoundError("Comparison report version not found.")

    authorize_case_access(user, previous_report.case_id, require_write=False)
    if previous_report.case_id != current_report.case_id:
        raise ValidationError("Reports must belong to the same case to be compared.")

    diff = compute_report_diff(
        previous_report,
        current_report,
        _latest_truth_check(previous_report.id),
        _latest_truth_check(current_report.id),
    )

    record_audit_event(
        "REPORT_COMPARED",
        "generated_report",
        user_id=user.id,
        case_id=current_report.case_id,
        entity_id=current_report.id,
        details={"compared_with_report_id": str(previous_report.id)},
    )
    db.session.commit()

    return success_response(
        data={"diff": diff},
        message="Report comparison completed.",
    )
