"""Privacy Guardian PII detection and non-destructive redacted copy generation."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import uuid
from pathlib import Path
from typing import Any

from flask import current_app

from app.errors import ValidationError
from app.models.evidence import EvidenceRecord
from app.services.analysis_service import read_working_evidence_text
from app.services.evidence_service import calculate_sha256_file, resolve_storage_path

TEXT_REDACTABLE_TYPES = frozenset({"txt", "log", "csv", "json"})

PII_PATTERNS: dict[str, tuple[re.Pattern[str], str, str]] = {
    "email": (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
        "high",
    ),
    "phone": (
        re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}|\d{5}[\s.-]\d{5})(?!\w)"),
        "[REDACTED_PHONE]",
        "high",
    ),
    "aadhaar_like": (
        re.compile(r"\b[2-9]\d{3}\s\d{4}\s\d{4}\b"),
        "[REDACTED_AADHAAR]",
        "high",
    ),
    "pan_like": (
        re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
        "[REDACTED_PAN]",
        "high",
    ),
    "ssn_like": (
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
        "high",
    ),
    "credit_card_like": (
        re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
        "[REDACTED_CARD]",
        "high",
    ),
    "ip_address": (
        re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"),
        "[REDACTED_IP]",
        "medium",
    ),
}


def _passes_luhn(digits: str) -> bool:
    nums = [int(ch) for ch in digits if ch.isdigit()]
    if not (13 <= len(nums) <= 19):
        return False
    total = 0
    parity = len(nums) % 2
    for idx, val in enumerate(nums):
        if idx % 2 == parity:
            val *= 2
            if val > 9:
                val -= 9
        total += val
    return total % 10 == 0


def _mask_preview(category: str, value: str) -> str:
    if category == "email" and "@" in value:
        local, domain = value.split("@", 1)
        return f"{local[:1]}***@{domain}"
    if len(value) <= 4:
        return "****"
    return "*" * (len(value) - 4) + value[-4:]


def scan_text_for_pii(text: str) -> dict[str, Any]:
    """Scan text for sensitive identifiers and return masked previews only."""
    findings: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    highest_risk = "none"
    risk_rank = {"none": 0, "low": 1, "medium": 2, "high": 3}

    for category, (pattern, placeholder, risk) in PII_PATTERNS.items():
        matches: list[str] = []
        for m in pattern.finditer(text):
            raw = m.group(0)
            if category == "credit_card_like":
                digits_only = re.sub(r"\D", "", raw)
                if not _passes_luhn(digits_only):
                    continue
            matches.append(raw)

        if matches:
            counts[category] = len(matches)
            if risk_rank[risk] > risk_rank[highest_risk]:
                highest_risk = risk
            unique_previews = list(dict.fromkeys(_mask_preview(category, v) for v in matches))[:5]
            findings.append(
                {
                    "category": category,
                    "count": len(matches),
                    "risk_level": risk,
                    "suggested_replacement": placeholder,
                    "masked_previews": unique_previews,
                }
            )

    return {
        "risk_level": highest_risk,
        "total_pii_matches": sum(counts.values()),
        "counts_by_category": counts,
        "findings": findings,
        "review_status": "pending_review",
    }


def create_redacted_copy(
    record: EvidenceRecord,
    categories: list[str] | None = None,
) -> dict[str, Any]:
    """Create a redacted copy in redacted/ without modifying originals/ or working/."""
    if record.file_type.lower() not in TEXT_REDACTABLE_TYPES:
        raise ValidationError(
            f"Automated redaction currently supports text-based formats ({', '.join(sorted(TEXT_REDACTABLE_TYPES))}). "
            f"Binary format '.{record.file_type}' must be redacted using a specialized tool."
        )

    selected = (
        [c.strip().lower() for c in categories if c.strip()]
        if categories
        else list(PII_PATTERNS.keys())
    )
    invalid = [c for c in selected if c not in PII_PATTERNS]
    if invalid:
        raise ValidationError(f"Unsupported PII categories: {', '.join(invalid)}.")

    original_text, note = read_working_evidence_text(record)
    if not original_text and note:
        raise ValidationError(f"Cannot generate redacted copy: {note}")

    redacted_text = original_text
    applied_counts: dict[str, int] = {}

    for category in selected:
        pattern, placeholder, _risk = PII_PATTERNS[category]

        def _replace(match: re.Match[str], cat: str = category, ph: str = placeholder) -> str:
            raw = match.group(0)
            if cat == "credit_card_like" and not _passes_luhn(re.sub(r"\D", "", raw)):
                return raw
            applied_counts[cat] = applied_counts.get(cat, 0) + 1
            return ph

        redacted_text = pattern.sub(_replace, redacted_text)

    redacted_dir = Path(current_app.config["EVIDENCE_REDACTED_DIR"])
    redacted_dir.mkdir(parents=True, exist_ok=True)
    redacted_filename = f"redacted_{uuid.uuid4().hex}.{record.file_type.lower()}"
    redacted_path = resolve_storage_path(redacted_dir, redacted_filename)

    encoded = redacted_text.encode("utf-8")
    with redacted_path.open("xb") as out:
        out.write(encoded)
    try:
        os.chmod(redacted_path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    except OSError:
        pass

    redacted_sha256 = hashlib.sha256(encoded).hexdigest()

    # Confirm original evidence hash remains untouched if present on disk.
    originals_dir = Path(current_app.config["EVIDENCE_ORIGINALS_DIR"])
    orig_path = resolve_storage_path(originals_dir, record.stored_filename)
    original_verified = False
    if orig_path.is_file():
        original_verified = calculate_sha256_file(orig_path) == record.sha256_hash

    return {
        "evidence_id": str(record.id),
        "redacted_file_reference": redacted_filename,
        "redacted_sha256": redacted_sha256,
        "redacted_size_bytes": len(encoded),
        "original_sha256": record.sha256_hash,
        "original_modified": False,
        "original_integrity_verified": original_verified,
        "redactions_applied": applied_counts,
        "total_redactions": sum(applied_counts.values()),
        "review_status": "pending_review",
    }
