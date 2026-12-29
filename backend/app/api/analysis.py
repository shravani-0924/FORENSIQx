"""Phase 6 Forensic Analysis Engine APIs."""

from __future__ import annotations

from flask import Blueprint, request
from marshmallow import RAISE, Schema, ValidationError as MarshmallowValidationError, fields

from app.errors import ValidationError
from app.extensions import db
from app.models.analysis import ForensicAnalysisResult
from app.models.evidence import EvidenceIntegrityCheck, EvidenceRecord
from app.models.report import GeneratedReport, ReportTruthCheck
from app.services.analysis_service import (
    build_forensic_timeline,
    detect_blind_spots,
    detect_contradictions,
    detect_unknowns,
    generate_alternative_explanations,
)
from app.services.audit_service import record_audit_event
from app.services.rbac import authorize_case_access, get_authenticated_user, require_auth
from app.utils.responses import success_response

analysis_bp = Blueprint("analysis", __name__)


def _load_json(schema: Schema) -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    try:
        return schema.load(payload)
    except MarshmallowValidationError as exc:
        raise ValidationError("Invalid request payload.", details=exc.messages) from exc


class ContradictionsSchema(Schema):
    class Meta:
        unknown = RAISE

    case_id = fields.UUID(required=True)
    statements = fields.List(fields.Dict(), required=False, load_default=list)


class CaseOnlySchema(Schema):
    class Meta:
        unknown = RAISE

    case_id = fields.UUID(required=True)


class AlternativeExplanationsSchema(Schema):
    class Meta:
        unknown = RAISE

    case_id = fields.UUID(required=True)
    incident_summary = fields.String(required=False, load_default=None, allow_none=True)


class TimelineSchema(Schema):
    class Meta:
        unknown = RAISE

    case_id = fields.UUID(required=True)
    events = fields.List(fields.Dict(), required=False, load_default=list)


class BlindSpotsSchema(Schema):
    class Meta:
        unknown = RAISE

    case_id = fields.UUID(required=True)
    investigator_notes = fields.List(fields.String(), required=False, load_default=list)


def _latest_integrity_checks(evidence_records: list[EvidenceRecord]) -> dict[str, EvidenceIntegrityCheck]:
    latest: dict[str, EvidenceIntegrityCheck] = {}
    for evd in evidence_records:
        chk = (
            db.session.query(EvidenceIntegrityCheck)
            .filter_by(evidence_id=evd.id)
            .order_by(EvidenceIntegrityCheck.checked_at.desc())
            .first()
        )
        if chk:
            latest[str(evd.id)] = chk
    return latest


@analysis_bp.post("/analysis/contradictions")
@require_auth
def analyze_contradictions():
    """Compare statements across case evidence and identify possible contradictions."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(ContradictionsSchema())
    case = authorize_case_access(user, data["case_id"], require_write=False)

    evidence_records = db.session.query(EvidenceRecord).filter_by(case_id=case.id).all()
    conflicts, ai_used, engine = detect_contradictions(
        case, evidence_records, extra_statements=data["statements"]
    )
    refs = [{"evidence_id": str(e.id), "filename": e.original_filename} for e in evidence_records]
    avg_conf = (
        round(sum(c["confidence"] for c in conflicts) / len(conflicts), 2)
        if conflicts
        else None
    )

    record = ForensicAnalysisResult(
        case_id=case.id,
        analysis_type="contradiction_detection",
        result={"ai_used": ai_used, "engine": engine, "conflict_count": len(conflicts)},
        confidence=avg_conf,
        findings=conflicts,
        evidence_references=refs,
        review_status="pending_review",
        created_by_id=user.id,
    )
    db.session.add(record)
    db.session.flush()
    record_audit_event(
        "ANALYSIS_CONTRADICTIONS_RUN",
        "forensic_analysis_result",
        user_id=user.id,
        case_id=case.id,
        entity_id=record.id,
        details={"engine": engine, "ai_used": ai_used, "conflict_count": len(conflicts)},
    )
    db.session.commit()

    return success_response(
        data={
            "analysis_id": str(record.id),
            "conflicts": conflicts,
            "ai_used": ai_used,
            "engine": engine,
            "review_status": record.review_status,
        },
        message="Contradiction detection completed.",
    )


@analysis_bp.post("/analysis/unknowns")
@require_auth
def analyze_unknowns():
    """Detect missing evidence, missing timestamps, unverified claims, and gaps."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(CaseOnlySchema())
    case = authorize_case_access(user, data["case_id"], require_write=False)

    evidence_records = db.session.query(EvidenceRecord).filter_by(case_id=case.id).all()
    analysis_results = db.session.query(ForensicAnalysisResult).filter_by(case_id=case.id).all()
    latest_checks = _latest_integrity_checks(evidence_records)

    payload, ai_used, engine = detect_unknowns(
        case, evidence_records, analysis_results, latest_checks
    )

    record = ForensicAnalysisResult(
        case_id=case.id,
        analysis_type="unknown_gap_detection",
        result={"ai_used": ai_used, "engine": engine, "gap_count": len(payload["missing_information"])},
        findings=payload["missing_information"],
        evidence_references=[{"evidence_id": str(e.id)} for e in evidence_records],
        review_status="pending_review",
        created_by_id=user.id,
    )
    db.session.add(record)
    db.session.flush()
    record_audit_event(
        "ANALYSIS_UNKNOWNS_RUN",
        "forensic_analysis_result",
        user_id=user.id,
        case_id=case.id,
        entity_id=record.id,
        details={"gap_count": len(payload["missing_information"]), "engine": engine},
    )
    db.session.commit()

    return success_response(
        data={"analysis_id": str(record.id), **payload, "ai_used": ai_used, "engine": engine},
        message="Missing information analysis completed.",
    )


@analysis_bp.post("/analysis/alternative-explanations")
@require_auth
def analyze_alternative_explanations():
    """Generate alternative explanations explicitly labeled as hypotheses."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(AlternativeExplanationsSchema())
    case = authorize_case_access(user, data["case_id"], require_write=False)

    evidence_records = db.session.query(EvidenceRecord).filter_by(case_id=case.id).all()
    analysis_results = db.session.query(ForensicAnalysisResult).filter_by(case_id=case.id).all()

    hypotheses, ai_used, engine = generate_alternative_explanations(
        case, evidence_records, analysis_results, incident_summary=data.get("incident_summary")
    )

    record = ForensicAnalysisResult(
        case_id=case.id,
        analysis_type="alternative_explanation",
        result={"ai_used": ai_used, "engine": engine, "hypothesis_count": len(hypotheses)},
        findings=hypotheses,
        evidence_references=[{"evidence_id": str(e.id)} for e in evidence_records],
        review_status="pending_review",
        created_by_id=user.id,
    )
    db.session.add(record)
    db.session.flush()
    record_audit_event(
        "ANALYSIS_ALTERNATIVE_EXPLANATIONS_RUN",
        "forensic_analysis_result",
        user_id=user.id,
        case_id=case.id,
        entity_id=record.id,
        details={"hypothesis_count": len(hypotheses), "engine": engine, "ai_used": ai_used},
    )
    db.session.commit()

    return success_response(
        data={
            "analysis_id": str(record.id),
            "hypotheses": hypotheses,
            "ai_used": ai_used,
            "engine": engine,
            "disclaimer": "All explanations are hypotheses pending investigator verification, never confirmed facts.",
            "review_status": record.review_status,
        },
        message="Alternative explanation hypotheses generated.",
    )


@analysis_bp.post("/analysis/timeline")
@require_auth
def analyze_timeline():
    """Normalize timestamps to UTC and build a chronologically sorted timeline."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(TimelineSchema())
    case = authorize_case_access(user, data["case_id"], require_write=False)

    evidence_records = db.session.query(EvidenceRecord).filter_by(case_id=case.id).all()
    timeline = build_forensic_timeline(evidence_records, supplied_events=data["events"])

    record = ForensicAnalysisResult(
        case_id=case.id,
        analysis_type="timeline_event",
        result={"event_count": timeline["event_count"], "clock_warning": timeline["clock_warning"]},
        findings=timeline["events"],
        evidence_references=[{"evidence_id": str(e.id)} for e in evidence_records],
        review_status="pending_review",
        created_by_id=user.id,
    )
    db.session.add(record)
    db.session.flush()
    record_audit_event(
        "ANALYSIS_TIMELINE_RUN",
        "forensic_analysis_result",
        user_id=user.id,
        case_id=case.id,
        entity_id=record.id,
        details={"event_count": timeline["event_count"]},
    )
    db.session.commit()

    return success_response(
        data={"analysis_id": str(record.id), **timeline},
        message="Forensic timeline generated.",
    )


@analysis_bp.post("/analysis/blind-spots")
@require_auth
def analyze_blind_spots():
    """Identify overlooked evidence, missing investigation steps, and unanswered questions."""
    user = get_authenticated_user(required_purpose="access")
    data = _load_json(BlindSpotsSchema())
    case = authorize_case_access(user, data["case_id"], require_write=False)

    evidence_records = db.session.query(EvidenceRecord).filter_by(case_id=case.id).all()
    analysis_results = db.session.query(ForensicAnalysisResult).filter_by(case_id=case.id).all()
    reports = db.session.query(GeneratedReport).filter_by(case_id=case.id).all()
    latest_checks = _latest_integrity_checks(evidence_records)
    latest_truth_checks: dict[str, ReportTruthCheck] = {}
    for rpt in reports:
        tc = (
            db.session.query(ReportTruthCheck)
            .filter_by(report_id=rpt.id)
            .order_by(ReportTruthCheck.checked_at.desc())
            .first()
        )
        if tc:
            latest_truth_checks[str(rpt.id)] = tc

    payload = detect_blind_spots(
        case,
        evidence_records,
        analysis_results,
        reports,
        latest_checks,
        latest_truth_checks,
        investigator_notes=data["investigator_notes"],
    )

    record = ForensicAnalysisResult(
        case_id=case.id,
        analysis_type="blind_spot_detection",
        result={"suggestion_count": len(payload["blind_spots"])},
        findings=payload["blind_spots"],
        evidence_references=[{"evidence_id": str(e.id)} for e in evidence_records],
        review_status="pending_review",
        created_by_id=user.id,
    )
    db.session.add(record)
    db.session.flush()
    record_audit_event(
        "ANALYSIS_BLIND_SPOTS_RUN",
        "forensic_analysis_result",
        user_id=user.id,
        case_id=case.id,
        entity_id=record.id,
        details={"suggestion_count": len(payload["blind_spots"])},
    )
    db.session.commit()

    return success_response(
        data={"analysis_id": str(record.id), **payload},
        message="Investigator blind spot analysis completed.",
    )
