"""Phase 6 Forensic Analysis Engine services.

Implements evidence-grounded analysis for:
- Contradiction Detective
- What We Don't Know Detector
- Alternative Explanation Generator
- Forensic Time Machine
- Investigator Blind Spot Detector

All outputs default to review_status='pending_review'. Hypotheses and suggestions
are never presented as confirmed facts.
"""

from __future__ import annotations

import re
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET
from flask import current_app
from pypdf import PdfReader

from app.errors import ServiceUnavailableError
from app.models.analysis import ForensicAnalysisResult
from app.models.case import InvestigationCase
from app.models.evidence import EvidenceIntegrityCheck, EvidenceRecord
from app.models.report import GeneratedReport, ReportTruthCheck
from app.services.ai_provider import call_json_completion, get_ai_status, is_ai_configured
from app.services.evidence_service import resolve_storage_path

MAX_EXTRACTED_TEXT_CHARS = 250_000
MAX_PDF_PAGES_FOR_ANALYSIS = 25

TIME_RE = re.compile(
    r"\b(?P<date>\d{4}-\d{2}-\d{2})[T ](?P<time>\d{2}:\d{2}:\d{2})(?:\.\d+)?(?P<tz>Z|[+-]\d{2}:\d{2})?\b"
)
CLOCK_TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})(?:\s?(AM|PM|am|pm))?\b")
NEGATION_PAIRS: tuple[tuple[str, str], ...] = (
    ("authorized", "unauthorized"),
    ("approved", "rejected"),
    ("enabled", "disabled"),
    ("allowed", "denied"),
    ("present", "absent"),
    ("success", "failed"),
    ("succeeded", "failed"),
    ("accessed", "did not access"),
    ("logged in", "never logged in"),
    ("modified", "unmodified"),
)
STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "was", "were",
        "are", "not", "did", "has", "have", "had", "into", "onto", "over",
        "under", "file", "user", "case", "event", "time", "log", "line",
    }
)


def read_working_evidence_text(record: EvidenceRecord) -> tuple[str, str | None]:
    """Read text strictly from the working copy (never modifying originals/).

    Returns (extracted_text, note_if_limited).
    """
    working_dir = Path(current_app.config["EVIDENCE_WORKING_DIR"])
    try:
        path = resolve_storage_path(working_dir, record.stored_filename)
    except Exception:
        return "", "Working copy path validation failed."

    if not path.is_file():
        return "", "Working copy not found; original evidence was not modified."

    ext = record.file_type.lower()
    try:
        if ext in {"txt", "log", "csv", "json"}:
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                text = path.read_text(encoding="latin-1", errors="replace")
            return text[:MAX_EXTRACTED_TEXT_CHARS], None

        if ext == "pdf":
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                return "", "PDF is encrypted; text could not be extracted."
            chunks: list[str] = []
            for page in reader.pages[:MAX_PDF_PAGES_FOR_ANALYSIS]:
                chunks.append(page.extract_text() or "")
            return "\n".join(chunks)[:MAX_EXTRACTED_TEXT_CHARS], None

        if ext == "docx":
            with zipfile.ZipFile(path, "r") as zf:
                if "word/document.xml" not in zf.namelist():
                    return "", "DOCX missing document.xml."
                xml_bytes = zf.read("word/document.xml")
            root = SafeET.fromstring(xml_bytes)
            parts = [elem.text for elem in root.iter() if elem.text and elem.text.strip()]
            return " ".join(parts)[:MAX_EXTRACTED_TEXT_CHARS], None

        if ext in {"jpg", "jpeg", "png"}:
            return "", "Image text extraction requires OCR (not configured in this environment)."

        return "", f"No text extractor registered for '.{ext}'."
    except Exception as exc:
        return "", f"Safe text extraction failed ({type(exc).__name__})."


def _extract_candidate_statements(text: str, *, max_items: int = 40) -> list[str]:
    items: list[str] = []
    for raw in re.split(r"[\r\n]+|(?<=[.!?])\s+", text):
        cleaned = raw.strip()
        if len(cleaned) >= 10:
            items.append(cleaned[:500])
        if len(items) >= max_items:
            break
    return items


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z]{4,}", text.lower())
        if tok not in STOPWORDS
    }


def detect_contradictions(
    case: InvestigationCase,
    evidence_records: list[EvidenceRecord],
    extra_statements: list[dict[str, str]] | None = None,
) -> tuple[list[dict[str, Any]], bool, str]:
    """Compare statements across different sources and detect possible conflicts.

    Never invents contradictions when none are supported by the inputs.
    """
    sourced: list[dict[str, str]] = []
    for evd in evidence_records:
        text, _note = read_working_evidence_text(evd)
        for stmt in _extract_candidate_statements(text, max_items=25):
            sourced.append(
                {
                    "source_id": str(evd.id),
                    "source_label": evd.original_filename,
                    "source_type": "evidence",
                    "statement": stmt,
                }
            )
    for idx, entry in enumerate(extra_statements or [], start=1):
        stmt = str(entry.get("text", "")).strip()
        if stmt:
            sourced.append(
                {
                    "source_id": str(entry.get("evidence_id") or f"statement:{idx}"),
                    "source_label": str(entry.get("source") or f"Statement {idx}"),
                    "source_type": "statement",
                    "statement": stmt[:500],
                }
            )

    if len(sourced) < 2:
        return [], False, "deterministic_conflict_matcher"

    if is_ai_configured():
        prompt = (
            "Compare the statements below across DIFFERENT sources and return ONLY a JSON array "
            "of genuine possible contradictions. Return [] if none exist; NEVER invent conflicts. "
            "Each item keys: statement_a, source_a, statement_b, source_b, reason, confidence (0..1), "
            "review_status ('pending_review').\n"
            f"CASE: {case.case_number}\nSTATEMENTS: {sourced[:60]}"
        )
        try:
            ai_res = call_json_completion(
                "You are an objective digital forensics analyst. Never fabricate contradictions.",
                prompt,
                temperature=0.0,
            )
            if isinstance(ai_res, list):
                normalized: list[dict[str, Any]] = []
                for item in ai_res:
                    if not isinstance(item, dict):
                        continue
                    conf = item.get("confidence")
                    conf_val = float(conf) if isinstance(conf, (int, float)) and 0.0 <= float(conf) <= 1.0 else 0.5
                    normalized.append(
                        {
                            "statement_a": str(item.get("statement_a", "")),
                            "source_a": str(item.get("source_a", "")),
                            "statement_b": str(item.get("statement_b", "")),
                            "source_b": str(item.get("source_b", "")),
                            "reason": str(item.get("reason", "Potential conflict flagged by AI analysis.")),
                            "confidence": round(conf_val, 2),
                            "review_status": "pending_review",
                        }
                    )
                return normalized, True, f"ai_provider:{get_ai_status()['provider']}"
        except ServiceUnavailableError:
            pass

    conflicts: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()

    for i in range(len(sourced)):
        a = sourced[i]
        a_low = a["statement"].lower()
        a_tokens = _content_tokens(a_low)
        a_times = {f"{m[0]}{m[1].upper() if m[1] else ''}" for m in CLOCK_TIME_RE.findall(a["statement"])}

        for j in range(i + 1, len(sourced)):
            b = sourced[j]
            if a["source_id"] == b["source_id"] and a["source_label"] == b["source_label"]:
                continue

            b_low = b["statement"].lower()
            b_tokens = _content_tokens(b_low)
            shared = a_tokens & b_tokens
            if len(shared) < 1:
                continue

            reason: str | None = None
            confidence = 0.0

            for pos, neg in NEGATION_PAIRS:
                if (pos in a_low and neg in b_low) or (neg in a_low and pos in b_low):
                    reason = (
                        f"Conflicting polarity terms ('{pos}' vs '{neg}') regarding "
                        f"shared context: {', '.join(sorted(shared)[:4])}."
                    )
                    confidence = 0.72
                    break

            if reason is None and a_times and len(shared) >= 2:
                b_times = {
                    f"{m[0]}{m[1].upper() if m[1] else ''}"
                    for m in CLOCK_TIME_RE.findall(b["statement"])
                }
                if b_times and a_times.isdisjoint(b_times):
                    reason = (
                        f"Different clock times reported ({', '.join(sorted(a_times))} vs "
                        f"{', '.join(sorted(b_times))}) for overlapping context: "
                        f"{', '.join(sorted(shared)[:4])}. Verify device clock skew and timezone."
                    )
                    confidence = 0.65

            if reason:
                key = (a["statement"], b["statement"])
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                conflicts.append(
                    {
                        "statement_a": a["statement"],
                        "source_a": {"id": a["source_id"], "label": a["source_label"], "type": a["source_type"]},
                        "statement_b": b["statement"],
                        "source_b": {"id": b["source_id"], "label": b["source_label"], "type": b["source_type"]},
                        "reason": reason,
                        "confidence": confidence,
                        "review_status": "pending_review",
                    }
                )

    return conflicts, False, "deterministic_conflict_matcher"


def detect_unknowns(
    case: InvestigationCase,
    evidence_records: list[EvidenceRecord],
    analysis_results: list[ForensicAnalysisResult],
    latest_checks: dict[str, EvidenceIntegrityCheck],
) -> tuple[dict[str, Any], bool, str]:
    """Identify missing evidence, timestamps, unverified claims, and documentation gaps."""
    gaps: list[dict[str, str]] = []
    questions: list[str] = []

    if not case.description:
        gaps.append(
            {
                "category": "documentation_gap",
                "description": "Case description is empty.",
                "explanation": "Without case scope documentation, investigators cannot confirm whether all relevant sources are collected.",
            }
        )
        questions.append("What is the documented incident scope, date window, and affected system list?")

    if not case.assigned_investigator_id:
        gaps.append(
            {
                "category": "missing_investigation_information",
                "description": "No investigator is formally assigned to this case.",
                "explanation": "Clear ownership is required for accountability and handover tracking.",
            }
        )
        questions.append("Who is the designated primary investigator responsible for this case?")

    if not evidence_records:
        gaps.append(
            {
                "category": "missing_evidence",
                "description": "No evidence records are attached to this case.",
                "explanation": "Findings cannot be established without underlying digital evidence.",
            }
        )
        questions.append("Which primary device images, server logs, emails, or statements need to be collected?")
    else:
        file_types = {evd.file_type for evd in evidence_records}
        if not (file_types & {"log", "csv", "json"}):
            gaps.append(
                {
                    "category": "missing_evidence",
                    "description": "No structured system or authentication logs (LOG/CSV/JSON) are attached.",
                    "explanation": "Timeline corroboration is weaker without machine-generated event logs.",
                }
            )
            questions.append("Are authentication, firewall, email, or endpoint logs available for this incident window?")

        if not (file_types & {"pdf", "docx", "txt"}):
            gaps.append(
                {
                    "category": "missing_evidence",
                    "description": "No narrative witness statements or incident documentation (PDF/DOCX/TXT) are attached.",
                    "explanation": "Technical artifacts alone may omit context such as authorized maintenance or user intent.",
                }
            )
            questions.append("Have written witness/custodian statements or change tickets been collected?")

        for evd in evidence_records:
            chk = latest_checks.get(str(evd.id))
            if not chk:
                gaps.append(
                    {
                        "category": "unverified_claim",
                        "description": f"Evidence '{evd.original_filename}' ({evd.id}) has not had a SHA-256 re-verification check.",
                        "explanation": "Integrity status remains unconfirmed since initial upload.",
                    }
                )
            elif chk.status != "MATCH":
                gaps.append(
                    {
                        "category": "unverified_claim",
                        "description": f"Evidence '{evd.original_filename}' ({evd.id}) integrity check status is {chk.status}.",
                        "explanation": "Altered or missing evidence undermines reliance on its contents.",
                    }
                )

            text, note = read_working_evidence_text(evd)
            if evd.file_type in {"jpg", "jpeg", "png"} and not text:
                gaps.append(
                    {
                        "category": "missing_investigation_information",
                        "description": f"Image evidence '{evd.original_filename}' ({evd.id}) has no extracted text (OCR unavailable).",
                        "explanation": "Visual content must be manually reviewed by an investigator.",
                    }
                )
            elif text and not TIME_RE.search(text) and not CLOCK_TIME_RE.search(text):
                gaps.append(
                    {
                        "category": "missing_timestamps",
                        "description": f"No explicit timestamps detected inside '{evd.original_filename}' ({evd.id}).",
                        "explanation": "Events inside this record cannot be placed accurately on the chronological timeline.",
                    }
                )
                questions.append(f"What is the verified acquisition/event time window for '{evd.original_filename}'?")
            elif note:
                gaps.append(
                    {
                        "category": "documentation_gap",
                        "description": f"Text extraction note for '{evd.original_filename}': {note}",
                        "explanation": "Contents may require manual review.",
                    }
                )

    pending_reviews = [a for a in analysis_results if a.review_status == "pending_review"]
    if pending_reviews:
        gaps.append(
            {
                "category": "unverified_claim",
                "description": f"{len(pending_reviews)} analysis record(s) remain in 'pending_review' status.",
                "explanation": "Unreviewed automated or AI outputs must not be treated as confirmed findings.",
            }
        )
        questions.append("Which pending analysis results have been independently verified by an investigator?")

    if not questions:
        questions.append("Are there off-system communications, backups, or third-party cloud logs outside current case scope?")

    payload = {
        "missing_information": gaps,
        "investigative_questions": questions,
        "negative_findings_note": (
            "Missing information is strictly distinct from negative findings. "
            "Absence of evidence or timestamps does NOT prove an event did not occur."
        ),
        "review_status": "pending_review",
    }
    return payload, False, "deterministic_gap_detector"


def generate_alternative_explanations(
    case: InvestigationCase,
    evidence_records: list[EvidenceRecord],
    analysis_results: list[ForensicAnalysisResult],
    incident_summary: str | None = None,
) -> tuple[list[dict[str, Any]], bool, str]:
    """Generate multiple alternative hypotheses clearly marked as non-confirmed."""
    evd_ids = [str(e.id) for e in evidence_records]
    evd_summary = [
        {"id": str(e.id), "filename": e.original_filename, "type": e.file_type, "status": e.status}
        for e in evidence_records
    ]

    if is_ai_configured():
        prompt = (
            "Generate 2 to 4 plausible alternative explanations for this digital forensic case. "
            "Return ONLY a JSON array of objects with keys: title, description, "
            "supporting_evidence (list), contradicting_evidence (list), assumptions (list), "
            "missing_information (list). Do NOT declare any explanation correct.\n"
            f"CASE: {case.case_number} | {case.title} | {incident_summary or case.description or ''}\n"
            f"EVIDENCE: {evd_summary}"
        )
        try:
            ai_res = call_json_completion(
                "You are a neutral digital forensics analyst. Every explanation is a hypothesis, never a confirmed fact.",
                prompt,
                temperature=0.3,
            )
            if isinstance(ai_res, list) and ai_res:
                hyps: list[dict[str, Any]] = []
                for item in ai_res:
                    if not isinstance(item, dict):
                        continue
                    hyps.append(
                        {
                            "title": str(item.get("title", "Alternative Hypothesis")),
                            "description": str(item.get("description", "")),
                            "supporting_evidence": item.get("supporting_evidence", []) if isinstance(item.get("supporting_evidence"), list) else [],
                            "contradicting_evidence": item.get("contradicting_evidence", []) if isinstance(item.get("contradicting_evidence"), list) else [],
                            "assumptions": item.get("assumptions", []) if isinstance(item.get("assumptions"), list) else [],
                            "missing_information": item.get("missing_information", []) if isinstance(item.get("missing_information"), list) else [],
                            "is_hypothesis": True,
                            "confirmed_fact": False,
                            "review_status": "pending_review",
                        }
                    )
                if hyps:
                    return hyps, True, f"ai_provider:{get_ai_status()['provider']}"
        except ServiceUnavailableError:
            pass

    has_conflicts = any(a.analysis_type == "contradiction_detection" and a.findings for a in analysis_results)
    hypotheses: list[dict[str, Any]] = [
        {
            "title": "Hypothesis 1: External Unauthorized Access",
            "description": (
                f"Activity documented in {case.case_number} may be explained by an external actor "
                "using compromised credentials or an exposed service."
            ),
            "supporting_evidence": evd_ids[:3],
            "contradicting_evidence": [],
            "assumptions": [
                "Relevant authentication events were captured without log loss.",
                "Device timestamps reflect approximate real-world order.",
            ],
            "missing_information": [
                "Corroborating IP reputation, ISP/VPN logs, and MFA challenge telemetry.",
            ],
            "is_hypothesis": True,
            "confirmed_fact": False,
            "review_status": "pending_review",
        },
        {
            "title": "Hypothesis 2: Authorized User or Misconfigured Automation",
            "description": (
                "Observed events may represent legitimate administrative activity, shared credentials, "
                "or scheduled automation that was not documented in case notes."
            ),
            "supporting_evidence": evd_ids[:2] if len(evd_ids) >= 2 else evd_ids,
            "contradicting_evidence": (
                ["Flagged contradictions exist in case analysis records."] if has_conflicts else []
            ),
            "assumptions": [
                "Change-management tickets or verbal approvals may not yet be attached.",
            ],
            "missing_information": [
                "Written custodian confirmation and maintenance/ticket logs for the incident period.",
            ],
            "is_hypothesis": True,
            "confirmed_fact": False,
            "review_status": "pending_review",
        },
        {
            "title": "Hypothesis 3: Clock Skew or Incomplete Artifact Context",
            "description": (
                "Apparent anomalies in sequencing or statements may stem from unsynchronized device "
                "clocks, timezone misinterpretation, or missing intermediate logs."
            ),
            "supporting_evidence": evd_ids[:1],
            "contradicting_evidence": [],
            "assumptions": [
                "Source devices may not have been NTP-synchronized at the time of capture.",
            ],
            "missing_information": [
                "NTP/offset verification for every device contributing evidence.",
            ],
            "is_hypothesis": True,
            "confirmed_fact": False,
            "review_status": "pending_review",
        },
    ]
    return hypotheses, False, "deterministic_hypothesis_framework"


def _parse_event_timestamp(
    raw_ts: str,
    tz_hint: str | None = None,
    clock_offset_seconds: int = 0,
) -> tuple[datetime, str, str, bool, str | None]:
    """Parse timestamp, preserve original timezone, apply clock offset, normalize to UTC."""
    cleaned = raw_ts.strip().replace(" ", "T")
    if cleaned.endswith("Z"):
        iso_candidate = cleaned[:-1] + "+00:00"
    else:
        iso_candidate = cleaned
    dt = datetime.fromisoformat(iso_candidate)

    uncertain = False
    uncertainty_notes: list[str] = []

    if dt.tzinfo is not None:
        original_tz = dt.tzname() or str(dt.tzinfo)
        utc_dt = dt.astimezone(timezone.utc)
        local_display = dt.isoformat()
    elif tz_hint and tz_hint.strip().upper() == "UTC":
        original_tz = "UTC"
        utc_dt = dt.replace(tzinfo=timezone.utc)
        local_display = utc_dt.isoformat()
    elif tz_hint and re.match(r"^[+-]\d{2}:\d{2}$", tz_hint.strip()):
        sign = 1 if tz_hint.strip()[0] == "+" else -1
        hh, mm = map(int, tz_hint.strip()[1:].split(":"))
        tz_obj = timezone(timedelta(hours=sign * hh, minutes=sign * mm))
        local_dt = dt.replace(tzinfo=tz_obj)
        original_tz = tz_hint.strip()
        utc_dt = local_dt.astimezone(timezone.utc)
        local_display = local_dt.isoformat()
    else:
        original_tz = tz_hint or "unspecified"
        utc_dt = dt.replace(tzinfo=timezone.utc)
        local_display = f"{dt.isoformat()} (timezone unspecified)"
        uncertain = True
        uncertainty_notes.append("Original timezone unspecified; UTC assumed tentatively.")

    if clock_offset_seconds:
        utc_dt = utc_dt - timedelta(seconds=clock_offset_seconds)
        uncertain = True
        uncertainty_notes.append(
            f"Adjusted by device_clock_offset_seconds={clock_offset_seconds}s."
        )

    note = " ".join(uncertainty_notes) if uncertainty_notes else None
    return utc_dt, original_tz, local_display, uncertain, note


def build_forensic_timeline(
    evidence_records: list[EvidenceRecord],
    supplied_events: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a chronologically sorted UTC-normalized timeline preserving original timezones."""
    events: list[dict[str, Any]] = []

    for item in supplied_events or []:
        raw_ts = str(item.get("timestamp", "")).strip()
        if not raw_ts:
            continue
        offset = int(item.get("device_clock_offset_seconds") or 0)
        try:
            utc_dt, orig_tz, local_disp, uncertain, note = _parse_event_timestamp(
                raw_ts,
                tz_hint=item.get("timezone"),
                clock_offset_seconds=offset,
            )
        except ValueError:
            continue
        custom_note = str(item.get("uncertainty_note") or "").strip() or None
        final_note = " ".join(filter(None, [note, custom_note])) or None
        events.append(
            {
                "description": str(item.get("description", "Supplied event")),
                "original_timestamp": raw_ts,
                "original_timezone": orig_tz,
                "local_time": local_disp,
                "normalized_utc": utc_dt.isoformat().replace("+00:00", "Z"),
                "device_clock_offset_seconds": offset,
                "is_uncertain_or_estimated": uncertain or bool(custom_note),
                "uncertainty_note": final_note,
                "source": str(item.get("source", "investigator_input")),
                "evidence_id": str(item["evidence_id"]) if item.get("evidence_id") else None,
            }
        )

    for evd in evidence_records:
        # Always include immutable ingestion timestamp.
        upload_utc = evd.uploaded_at.astimezone(timezone.utc)
        events.append(
            {
                "description": f"Evidence ingested: {evd.original_filename}",
                "original_timestamp": upload_utc.isoformat().replace("+00:00", "Z"),
                "original_timezone": "UTC",
                "local_time": upload_utc.isoformat().replace("+00:00", "Z"),
                "normalized_utc": upload_utc.isoformat().replace("+00:00", "Z"),
                "device_clock_offset_seconds": 0,
                "is_uncertain_or_estimated": False,
                "uncertainty_note": "Server ingestion timestamp (UTC); not necessarily original event time.",
                "source": "system_ingestion",
                "evidence_id": str(evd.id),
            }
        )

        # Extract timestamps found inside working-copy text/logs (cap per file to keep output concise).
        text, _note = read_working_evidence_text(evd)
        for match in list(TIME_RE.finditer(text))[:30]:
            raw_found = match.group(0)
            tz_part = match.group("tz")
            try:
                utc_dt, orig_tz, local_disp, uncertain, note = _parse_event_timestamp(
                    raw_found, tz_hint=tz_part
                )
            except ValueError:
                continue
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.end())
            snippet = text[line_start : (line_end if line_end != -1 else len(text))].strip()[:220]
            events.append(
                {
                    "description": snippet or f"Timestamped entry in {evd.original_filename}",
                    "original_timestamp": raw_found,
                    "original_timezone": orig_tz,
                    "local_time": local_disp,
                    "normalized_utc": utc_dt.isoformat().replace("+00:00", "Z"),
                    "device_clock_offset_seconds": 0,
                    "is_uncertain_or_estimated": True if uncertain else True,
                    "uncertainty_note": note
                    or "Extracted from evidence content; verify source device clock synchronization.",
                    "source": evd.original_filename,
                    "evidence_id": str(evd.id),
                }
            )

    events.sort(key=lambda e: e["normalized_utc"])
    return {
        "events": events,
        "event_count": len(events),
        "clock_warning": (
            "Device clocks are NOT assumed accurate or synchronized. "
            "Review timezone assumptions and clock offsets before relying on event order."
        ),
        "review_status": "pending_review",
    }


def detect_blind_spots(
    case: InvestigationCase,
    evidence_records: list[EvidenceRecord],
    analysis_results: list[ForensicAnalysisResult],
    reports: list[GeneratedReport],
    latest_checks: dict[str, EvidenceIntegrityCheck],
    latest_truth_checks: dict[str, ReportTruthCheck],
    investigator_notes: list[str] | None = None,
) -> dict[str, Any]:
    """Highlight overlooked evidence, missing steps, unanswered questions, and documentation gaps."""
    suggestions: list[dict[str, Any]] = []
    referenced_evd_ids: set[str] = set()
    analysis_types: set[str] = set()

    for res in analysis_results:
        analysis_types.add(res.analysis_type)
        if res.evidence_id:
            referenced_evd_ids.add(str(res.evidence_id))
        for ref in res.evidence_references or []:
            if isinstance(ref, dict) and ref.get("evidence_id"):
                referenced_evd_ids.add(str(ref["evidence_id"]))
            elif isinstance(ref, str):
                referenced_evd_ids.add(ref)

    for evd in evidence_records:
        eid = str(evd.id)
        if eid not in latest_checks:
            suggestions.append(
                {
                    "category": "unreviewed_evidence",
                    "description": f"Evidence '{evd.original_filename}' ({eid}) has no recorded SHA-256 re-verification check.",
                    "suggestion": "Run GET /api/v1/evidence/{id}/integrity before citing this item in final findings.",
                    "is_suggestion": True,
                    "confirmed_fact": False,
                }
            )
        if eid not in referenced_evd_ids:
            suggestions.append(
                {
                    "category": "overlooked_evidence",
                    "description": f"Evidence '{evd.original_filename}' ({eid}) is not yet referenced by any forensic analysis.",
                    "suggestion": "Confirm whether this item contains relevant timestamps, statements, or PII.",
                    "is_suggestion": True,
                    "confirmed_fact": False,
                }
            )

    expected_steps = {
        "timeline_event": "Run Forensic Time Machine to normalize and inspect chronological order.",
        "contradiction_detection": "Run Contradiction Detective across statements and logs.",
        "unknown_gap_detection": "Run What We Don't Know Detector to capture missing evidence.",
        "alternative_explanation": "Generate alternative hypotheses to reduce confirmation bias.",
        "privacy_scan": "Run Privacy Guardian before sharing or exporting case reports.",
    }
    for atype, advice in expected_steps.items():
        if atype not in analysis_types:
            suggestions.append(
                {
                    "category": "missing_investigation_step",
                    "description": f"Analysis step '{atype}' has not been executed for this case.",
                    "suggestion": advice,
                    "is_suggestion": True,
                    "confirmed_fact": False,
                }
            )

    # Flag duplicate hashes across distinct uploads (potentially overlooked relationship).
    by_hash: dict[str, list[str]] = {}
    for evd in evidence_records:
        by_hash.setdefault(evd.sha256_hash, []).append(evd.original_filename)
    for sha, names in by_hash.items():
        if len(names) > 1:
            suggestions.append(
                {
                    "category": "overlooked_relationship",
                    "description": f"Identical SHA-256 ({sha[:12]}...) shared by multiple evidence uploads: {', '.join(names)}.",
                    "suggestion": "Verify whether these are duplicate submissions or copies from different custodians.",
                    "is_suggestion": True,
                    "confirmed_fact": False,
                }
            )

    for rpt in reports:
        if rpt.id not in latest_truth_checks and str(rpt.id) not in latest_truth_checks:
            suggestions.append(
                {
                    "category": "incomplete_documentation",
                    "description": f"Report v{rpt.version} ({rpt.language.upper()}, status={rpt.status}) has not been truth-checked.",
                    "suggestion": "Run POST /api/v1/reports/{id}/truth-check prior to investigator approval.",
                    "is_suggestion": True,
                    "confirmed_fact": False,
                }
            )

    notes_list = [n.strip() for n in (investigator_notes or []) if isinstance(n, str) and n.strip()]
    unanswered_questions = [n for n in notes_list if "?" in n]
    for q in unanswered_questions:
        suggestions.append(
            {
                "category": "unanswered_question",
                "description": f"Open question in investigator notes: {q}",
                "suggestion": "Document evidence-backed follow-up or explicitly mark as unresolved.",
                "is_suggestion": True,
                "confirmed_fact": False,
            }
        )

    return {
        "previous_investigator_notes": notes_list,
        "blind_spots": suggestions,
        "disclaimer": "All blind-spot items are investigative suggestions, NOT confirmed findings.",
        "review_status": "pending_review",
    }
