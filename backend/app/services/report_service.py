"""Forensic report generation, PDF/DOCX export, truth checking, translation, and diffing."""

from __future__ import annotations

import difflib
import io
import os
import re
from collections import Counter
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from docx import Document
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.errors import ServiceUnavailableError, ValidationError
from app.models.analysis import ForensicAnalysisResult
from app.models.base import utc_now
from app.models.case import InvestigationCase
from app.models.evidence import EvidenceIntegrityCheck, EvidenceRecord
from app.models.report import (
    TRUTH_CHECK_CLASSIFICATIONS,
    GeneratedReport,
    ReportTruthCheck,
)
from app.services.ai_provider import (
    call_json_completion,
    call_text_completion,
    get_ai_status,
    is_ai_configured,
)

LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "mr": "Marathi",
}

UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
SHA256_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")
CASE_NUM_RE = re.compile(r"\bCASE-[A-Z0-9-]+\b")
EVD_NUM_RE = re.compile(r"\bEVD-[A-Z0-9-]+\b")
ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})\b")

HYPOTHESIS_CUES = (
    "possibly",
    "may have",
    "might have",
    "could have",
    "alternative explanation",
    "hypothesis",
    "plausible",
    "perhaps",
)
INFERENCE_CUES = (
    "suggests",
    "indicates",
    "appears to",
    "likely",
    "implies",
    "therefore",
    "inferred",
    "consistent with",
)
UNSUPPORTED_CUES = (
    "definitely",
    "conclusively proved",
    "undoubtedly",
    "beyond doubt",
    "100% certain",
    "confessed",
    "guilty",
)

DISCLAIMER_LINE = (
    "Note: Matching SHA-256 hashes establish matching file contents with extremely high "
    "confidence only; they do not independently prove authenticity, origin, ownership, "
    "or complete chain of custody. AI-assisted outputs require human investigator review "
    "and are never automatically approved as established facts."
)

_UNICODE_FONT_NAME: str | None = None
_UNICODE_FONT_CHECKED = False


def _get_pdf_font_name() -> str:
    """Register a system TrueType font with Devanagari support if available."""
    global _UNICODE_FONT_NAME, _UNICODE_FONT_CHECKED
    if _UNICODE_FONT_CHECKED:
        return _UNICODE_FONT_NAME or "Helvetica"
    _UNICODE_FONT_CHECKED = True

    candidates = [
        r"C:\Windows\Fonts\Nirmala.ttf",
        r"C:\Windows\Fonts\mangal.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                pdfmetrics.registerFont(TTFont("ForensiQxUnicode", path))
                _UNICODE_FONT_NAME = "ForensiQxUnicode"
                return _UNICODE_FONT_NAME
            except Exception:
                continue
    return "Helvetica"


def build_forensic_report_content(
    case: InvestigationCase,
    evidence_records: list[EvidenceRecord],
    analysis_results: list[ForensicAnalysisResult],
    latest_checks: dict[str, EvidenceIntegrityCheck],
    *,
    custom_summary: str | None = None,
) -> tuple[str, bool, str]:
    """Assemble a structured 10-section forensic report grounded strictly in DB records.

    Returns (report_markdown, ai_used, engine_label).
    Never fabricates findings when Phase 6 analysis records are absent.
    """
    generated_at = utc_now().isoformat().replace("+00:00", "Z")
    ai_used = False
    engine = "deterministic_record_builder"

    by_type: dict[str, list[ForensicAnalysisResult]] = {}
    for item in analysis_results:
        by_type.setdefault(item.analysis_type, []).append(item)

    summary_text = (
        custom_summary.strip()
        if custom_summary and custom_summary.strip()
        else (
            f"This forensic report consolidates recorded case data for {case.case_number} "
            f"({case.title}). {len(evidence_records)} evidence record(s) and "
            f"{len(analysis_results)} analysis record(s) are currently linked to this case."
        )
    )

    if is_ai_configured() and not custom_summary:
        try:
            ai_prompt = (
                f"Write a concise, strictly factual 2-3 sentence investigation summary using ONLY "
                f"the facts below. Do not invent events, names, or conclusions.\n"
                f"Case Number: {case.case_number}\n"
                f"Title: {case.title}\n"
                f"Status: {case.status}\n"
                f"Priority: {case.priority}\n"
                f"Evidence Count: {len(evidence_records)}\n"
                f"Analysis Records Count: {len(analysis_results)}\n"
            )
            ai_summary = call_text_completion(
                "You are a forensic reporting assistant. Never fabricate facts or evidence.",
                ai_prompt,
                temperature=0.0,
            )
            if ai_summary:
                summary_text = ai_summary
                ai_used = True
                engine = f"ai_provider:{get_ai_status()['provider']}"
        except ServiceUnavailableError:
            # Transparent fallback to deterministic summary if AI call fails.
            pass

    lines: list[str] = [
        f"# FORENSIQx Forensic Investigation Report",
        "",
        "## 1. Case Information",
        f"- Case Number: {case.case_number}",
        f"- Case ID: {case.id}",
        f"- Title: {case.title}",
        f"- Description: {case.description or 'Not provided.'}",
        f"- Status: {case.status}",
        f"- Priority: {case.priority}",
        f"- Created By User ID: {case.created_by_id}",
        f"- Assigned Investigator ID: {case.assigned_investigator_id or 'Unassigned'}",
        f"- Report Generated (UTC): {generated_at}",
        "",
        "## 2. Investigation Summary",
        summary_text,
        "",
        "## 3. Evidence Inventory",
    ]

    if evidence_records:
        for idx, evd in enumerate(evidence_records, start=1):
            lines.append(
                f"- EVD-{idx:03d} | ID: {evd.id} | File: {evd.original_filename} | "
                f"Type: {evd.file_type} | MIME: {evd.mime_type} | Size: {evd.file_size} bytes | "
                f"Uploaded (UTC): {evd.uploaded_at.isoformat()} | Status: {evd.status}"
            )
    else:
        lines.append("- No evidence records are attached to this case yet.")

    lines.extend(["", "## 4. Evidence SHA-256 Hashes"])
    if evidence_records:
        for idx, evd in enumerate(evidence_records, start=1):
            chk = latest_checks.get(str(evd.id))
            chk_status = chk.status if chk else "NOT_YET_REVERIFIED"
            lines.append(
                f"- EVD-{idx:03d} ({evd.id}): SHA-256 {evd.sha256_hash} | "
                f"Latest Integrity Status: {chk_status}"
            )
    else:
        lines.append("- No SHA-256 hashes recorded yet.")

    lines.extend(["", "## 5. Timeline of Events"])
    timeline_items = by_type.get("timeline_event", []) + by_type.get("timeline", [])
    if timeline_items:
        for item in timeline_items:
            lines.append(f"- Analysis {item.id} (review_status={item.review_status}): {item.findings}")
    else:
        lines.append(
            "- No forensic timeline records are available in the database yet."
        )

    lines.extend(["", "## 6. Contradictions Identified"])
    contradictions = by_type.get("contradiction_detection", [])
    if contradictions:
        for item in contradictions:
            lines.append(f"- Analysis {item.id} (review_status={item.review_status}): {item.findings}")
    else:
        lines.append("- No contradiction analysis records are available in the database yet.")

    lines.extend(["", "## 7. Missing Information"])
    unknowns = by_type.get("unknown_gap_detection", []) + by_type.get("blind_spot_detection", [])
    if unknowns:
        for item in unknowns:
            lines.append(f"- Analysis {item.id} (review_status={item.review_status}): {item.findings}")
    else:
        lines.append("- No missing-information or blind-spot records are available yet.")

    lines.extend(["", "## 8. Alternative Explanations"])
    alternatives = by_type.get("alternative_explanation", [])
    if alternatives:
        for item in alternatives:
            lines.append(
                f"- Hypothesis (NOT confirmed fact) {item.id} "
                f"(review_status={item.review_status}): {item.findings}"
            )
    else:
        lines.append("- No alternative explanation hypotheses are recorded yet.")

    lines.extend(["", "## 9. Findings and Limitations"])
    if analysis_results:
        for item in analysis_results:
            conf_str = f"{item.confidence:.2f}" if item.confidence is not None else "n/a"
            lines.append(
                f"- [{item.analysis_type}] ID: {item.id} | "
                f"Review Status: {item.review_status} | Confidence: {conf_str}"
            )
    else:
        lines.append("- No verified forensic findings have been recorded yet.")
    lines.append(f"- Limitation: {DISCLAIMER_LINE}")

    lines.extend(
        [
            "",
            "## 10. Investigator Review Section",
            "- Approval Status: PENDING HUMAN INVESTIGATOR REVIEW (Draft)",
            "- Reviewer Name / ID: ____________________________",
            "- Review Timestamp (UTC): ________________________",
            "- Investigator Decision: [ ] Approved  [ ] Revisions Requested  [ ] Rejected",
        ]
    )

    return "\n".join(lines), ai_used, engine


def export_report_pdf(report: GeneratedReport) -> bytes:
    """Render a GeneratedReport to standards-compliant PDF bytes."""
    buf = io.BytesIO()
    font_name = _get_pdf_font_name()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ForensiQxTitle",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=14,
        leading=18,
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "ForensiQxHeading",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=11,
        leading=15,
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ForensiQxBody",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=9,
        leading=12,
        spaceAfter=3,
    )

    story = [
        Paragraph(
            xml_escape(f"{report.report_title} (v{report.version}, {report.language.upper()})"),
            title_style,
        ),
        Paragraph(
            xml_escape(f"Status: {report.status} | Report ID: {report.id} | Case ID: {report.case_id}"),
            body_style,
        ),
        Spacer(1, 0.12 * inch),
    ]

    for raw_line in report.content.splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 0.06 * inch))
        elif line.startswith("## "):
            story.append(Paragraph(xml_escape(line[3:]), heading_style))
        elif line.startswith("# "):
            story.append(Paragraph(xml_escape(line[2:]), title_style))
        else:
            story.append(Paragraph(xml_escape(line), body_style))

    doc = SimpleDocTemplate(buf, pagesize=LETTER, title=report.report_title)
    doc.build(story)
    return buf.getvalue()


def export_report_docx(report: GeneratedReport) -> bytes:
    """Render a GeneratedReport to DOCX bytes with full UTF-8/Devanagari support."""
    document = Document()
    document.add_heading(
        f"{report.report_title} (v{report.version}, {report.language.upper()})",
        level=0,
    )
    document.add_paragraph(
        f"Status: {report.status} | Report ID: {report.id} | Case ID: {report.case_id}"
    )

    for raw_line in report.content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("## "):
            document.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            document.add_heading(line[2:], level=1)
        elif line.startswith("- "):
            document.add_paragraph(line[2:], style="List Bullet")
        else:
            document.add_paragraph(line)

    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def extract_report_statements(content: str) -> list[str]:
    """Extract factual/narrative statements from markdown report content."""
    statements: list[str] = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        if line.startswith(("Reviewer Name", "Review Timestamp", "Investigator Decision")):
            continue
        if line:
            statements.append(line)
    return statements


def _extract_reference_tokens(text: str) -> dict[str, set[str]]:
    return {
        "uuids": {m.lower() for m in UUID_RE.findall(text)},
        "sha256_hashes": {m.lower() for m in SHA256_RE.findall(text)},
        "case_numbers": set(CASE_NUM_RE.findall(text)),
        "evidence_labels": set(EVD_NUM_RE.findall(text)),
        "timestamps": set(ISO_TS_RE.findall(text)),
    }


def _deterministic_truth_check(
    statements: list[str],
    case: InvestigationCase,
    evidence_records: list[EvidenceRecord],
    analysis_results: list[ForensicAnalysisResult],
) -> list[dict[str, Any]]:
    """Rule-based transparent evidence-grounding fallback (ai_used=False)."""
    known_hashes = {evd.sha256_hash.lower(): str(evd.id) for evd in evidence_records}
    known_evd_ids = {str(evd.id).lower() for evd in evidence_records}
    known_filenames = {evd.original_filename.lower(): str(evd.id) for evd in evidence_records}
    known_analysis_ids = {str(a.id).lower() for a in analysis_results}
    case_id_lower = str(case.id).lower()

    results: list[dict[str, Any]] = []
    for stmt in statements:
        lower = stmt.lower()
        refs: list[str] = []
        tokens = _extract_reference_tokens(stmt)

        for sha in tokens["sha256_hashes"]:
            if sha in known_hashes:
                refs.append(f"evidence:{known_hashes[sha]}:sha256")
            else:
                results.append(
                    {
                        "original_statement": stmt,
                        "classification": "unsupported_claim",
                        "evidence_references": [],
                        "explanation": "Referenced SHA-256 hash does not match any evidence record in this case.",
                        "verification_status": "needs_review",
                        "suggested_correction": "Verify the SHA-256 hash against the case evidence inventory.",
                    }
                )
                break
        else:
            matched_case_fact = (
                case.case_number.lower() in lower
                or case_id_lower in lower
                or any(fn in lower for fn in known_filenames)
                or any(uid in known_evd_ids or uid in known_analysis_ids for uid in tokens["uuids"])
            )
            for fn, eid in known_filenames.items():
                if fn in lower:
                    refs.append(f"evidence:{eid}")
            for uid in tokens["uuids"]:
                if uid in known_evd_ids and f"evidence:{uid}" not in refs:
                    refs.append(f"evidence:{uid}")
                elif uid in known_analysis_ids:
                    refs.append(f"analysis:{uid}")

            if any(cue in lower for cue in HYPOTHESIS_CUES):
                classification = "hypothesis"
                explanation = "Statement uses tentative/hypothesis language and must not be presented as confirmed fact."
                verification_status = "pending_investigator_review"
                correction = "Keep explicitly labeled as a hypothesis pending corroboration."
            elif any(cue in lower for cue in UNSUPPORTED_CUES) and not refs:
                classification = "unsupported_claim"
                explanation = "Strong certainty claim lacks matching evidence references in this case."
                verification_status = "flagged_unsupported"
                correction = "Remove absolute wording or attach verified evidence references."
            elif any(cue in lower for cue in INFERENCE_CUES):
                classification = "inference"
                explanation = "Statement expresses an interpretation or inference rather than a direct record."
                verification_status = "pending_investigator_review"
                correction = "Explicitly attribute the supporting evidence and mark as investigator inference."
            elif matched_case_fact or stmt.startswith(
                ("Limitation:", "Note:", "Approval Status:", "No ", "Title:", "Description:", "Status:", "Priority:", "Created By", "Assigned Investigator", "Report Generated")
            ):
                classification = "supported_fact" if refs or matched_case_fact else "requires_verification"
                explanation = (
                    "Matched against stored case/evidence database records."
                    if classification == "supported_fact"
                    else "Standard report metadata or absence note requiring investigator confirmation."
                )
                verification_status = "verified_against_records" if classification == "supported_fact" else "pending_investigator_review"
                correction = None
            elif not refs:
                classification = "unsupported_claim"
                explanation = "No matching case evidence or analysis record found for this factual statement."
                verification_status = "flagged_unsupported"
                correction = "Attach supporting evidence IDs/hashes or mark explicitly as unverified."
            else:
                classification = "supported_fact"
                explanation = "Statement references valid records in this case."
                verification_status = "verified_against_records"
                correction = None

            results.append(
                {
                    "original_statement": stmt,
                    "classification": classification,
                    "evidence_references": sorted(set(refs)),
                    "explanation": explanation,
                    "verification_status": verification_status,
                    "suggested_correction": correction,
                }
            )
    return results


def run_truth_check(
    report: GeneratedReport,
    case: InvestigationCase,
    evidence_records: list[EvidenceRecord],
    analysis_results: list[ForensicAnalysisResult],
) -> tuple[list[dict[str, Any]], dict[str, int], str, bool, str]:
    """Analyze every report statement against case evidence.

    Never auto-approves the report. Returns
    (statements_result, summary_counts, overall_status, ai_used, engine_label).
    """
    statements = extract_report_statements(report.content)
    ai_used = False
    engine = "deterministic_evidence_matcher"
    checked: list[dict[str, Any]] | None = None

    if is_ai_configured() and statements:
        evd_context = [
            {
                "id": str(evd.id),
                "filename": evd.original_filename,
                "sha256_hash": evd.sha256_hash,
                "uploaded_at": evd.uploaded_at.isoformat(),
                "status": evd.status,
            }
            for evd in evidence_records
        ]
        prompt = (
            "Evaluate EACH statement strictly against the provided case evidence JSON. "
            "Respond ONLY with a JSON array of objects containing keys: "
            "original_statement, classification (one of: supported_fact, inference, "
            "hypothesis, unsupported_claim, requires_verification), evidence_references (list), "
            "explanation, verification_status, suggested_correction.\n"
            f"CASE: {case.case_number} | {case.title}\n"
            f"EVIDENCE: {evd_context}\n"
            f"STATEMENTS: {statements}"
        )
        try:
            ai_result = call_json_completion(
                "You are a strict digital forensics fact-checker. Never approve unsupported claims.",
                prompt,
                temperature=0.0,
            )
            if isinstance(ai_result, list) and ai_result:
                normalized: list[dict[str, Any]] = []
                for idx, entry in enumerate(ai_result):
                    if not isinstance(entry, dict):
                        continue
                    cls_name = str(entry.get("classification", "requires_verification")).strip().lower()
                    if cls_name not in TRUTH_CHECK_CLASSIFICATIONS:
                        cls_name = "requires_verification"
                    normalized.append(
                        {
                            "original_statement": str(
                                entry.get("original_statement")
                                or (statements[idx] if idx < len(statements) else "")
                            ),
                            "classification": cls_name,
                            "evidence_references": (
                                entry.get("evidence_references")
                                if isinstance(entry.get("evidence_references"), list)
                                else []
                            ),
                            "explanation": str(entry.get("explanation", "")),
                            "verification_status": str(
                                entry.get("verification_status", "pending_investigator_review")
                            ),
                            "suggested_correction": entry.get("suggested_correction"),
                        }
                    )
                if normalized:
                    checked = normalized
                    ai_used = True
                    engine = f"ai_provider:{get_ai_status()['provider']}"
        except ServiceUnavailableError:
            pass

    if checked is None:
        checked = _deterministic_truth_check(
            statements, case, evidence_records, analysis_results
        )

    counts = Counter(item["classification"] for item in checked)
    summary = {cls_name: counts.get(cls_name, 0) for cls_name in sorted(TRUTH_CHECK_CLASSIFICATIONS)}

    if summary["unsupported_claim"] > 0:
        overall_status = "has_unsupported_claims"
    elif summary["inference"] > 0 or summary["hypothesis"] > 0 or summary["requires_verification"] > 0:
        overall_status = "requires_review"
    else:
        overall_status = "checks_passed_pending_approval"

    return checked, summary, overall_status, ai_used, engine


def collect_protected_tokens(text: str) -> set[str]:
    """Collect forensic identifiers, hashes, and timestamps that must survive translation."""
    tokens: set[str] = set()
    for regex in (UUID_RE, SHA256_RE, CASE_NUM_RE, EVD_NUM_RE, ISO_TS_RE):
        tokens.update(regex.findall(text))
    return tokens


def translate_report_content(
    report: GeneratedReport,
    target_language: str,
) -> tuple[str, str, list[str], str]:
    """Translate a report using the configured AI provider while preserving forensic tokens.

    Returns (translated_title, translated_content, missing_protected_tokens, engine).
    Raises ServiceUnavailableError if AI provider is not configured.
    """
    if target_language not in LANGUAGE_NAMES:
        raise ValidationError("Unsupported target language. Use 'en', 'hi', or 'mr'.")
    if target_language == report.language:
        raise ValidationError(
            f"Report is already in '{target_language}'. Choose a different target language."
        )

    target_name = LANGUAGE_NAMES[target_language]
    source_name = LANGUAGE_NAMES.get(report.language, report.language)
    protected_tokens = sorted(collect_protected_tokens(report.content))

    system_prompt = (
        f"You are a certified forensic report translator translating from {source_name} to {target_name}. "
        "Preserve the exact markdown structure, section numbering, case IDs, evidence IDs, "
        "UUIDs, names, dates, UTC timestamps, SHA-256 hashes, and forensic terminology verbatim. "
        "Do NOT alter the meaning of any forensic finding or turn hypotheses into facts."
    )
    user_prompt = (
        f"Translate the following forensic report into {target_name}.\n"
        f"Protected tokens that MUST remain unchanged:\n{protected_tokens}\n\n"
        f"TITLE: {report.report_title}\n\n"
        f"CONTENT:\n{report.content}"
    )

    translated_content = call_text_completion(system_prompt, user_prompt, temperature=0.0)
    missing_tokens = [tok for tok in protected_tokens if tok not in translated_content]
    translated_title = f"{report.report_title} [{target_language.upper()}]"[:255]
    engine = f"ai_provider:{get_ai_status()['provider']}"
    return translated_title, translated_content, missing_tokens, engine


def compute_report_diff(
    previous_report: GeneratedReport,
    current_report: GeneratedReport,
    previous_check: ReportTruthCheck | None,
    current_check: ReportTruthCheck | None,
) -> dict[str, Any]:
    """Compute statement-level, evidence-reference, and verification-status diffs."""
    prev_stmts = extract_report_statements(previous_report.content)
    curr_stmts = extract_report_statements(current_report.content)

    matcher = difflib.SequenceMatcher(a=prev_stmts, b=curr_stmts)
    added: list[str] = []
    removed: list[str] = []
    modified: list[dict[str, str]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "insert":
            added.extend(curr_stmts[j1:j2])
        elif tag == "delete":
            removed.extend(prev_stmts[i1:i2])
        elif tag == "replace":
            prev_slice = prev_stmts[i1:i2]
            curr_slice = curr_stmts[j1:j2]
            pair_count = min(len(prev_slice), len(curr_slice))
            for k in range(pair_count):
                modified.append({"previous": prev_slice[k], "current": curr_slice[k]})
            if len(prev_slice) > pair_count:
                removed.extend(prev_slice[pair_count:])
            if len(curr_slice) > pair_count:
                added.extend(curr_slice[pair_count:])

    prev_refs = collect_protected_tokens(previous_report.content)
    curr_refs = collect_protected_tokens(current_report.content)

    return {
        "previous_report": {
            "id": str(previous_report.id),
            "version": previous_report.version,
            "language": previous_report.language,
            "status": previous_report.status,
        },
        "current_report": {
            "id": str(current_report.id),
            "version": current_report.version,
            "language": current_report.language,
            "status": current_report.status,
        },
        "added_statements": added,
        "removed_statements": removed,
        "modified_statements": modified,
        "changed_evidence_references": {
            "added": sorted(curr_refs - prev_refs),
            "removed": sorted(prev_refs - curr_refs),
        },
        "changed_verification_statuses": {
            "previous_report_status": previous_report.status,
            "current_report_status": current_report.status,
            "report_status_changed": previous_report.status != current_report.status,
            "previous_truth_check_status": (
                previous_check.overall_status if previous_check else None
            ),
            "current_truth_check_status": (
                current_check.overall_status if current_check else None
            ),
            "truth_check_status_changed": (
                (previous_check.overall_status if previous_check else None)
                != (current_check.overall_status if current_check else None)
            ),
        },
    }
