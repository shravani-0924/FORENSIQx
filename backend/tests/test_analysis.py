"""Phase 6 tests: Contradiction Detective, Unknowns, Alternatives, Time Machine, Blind Spots, Privacy Guardian."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

from app.models import AuditLog, EvidenceRecord, InvestigationCase, User

PASS = "ForensiQx!2026"


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login_token(client, email: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PASS})
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _seed_case(db_session):
    owner = User(name="Lead Inv", email="lead@forensiqx.local", role="lead_investigator")
    owner.set_password(PASS)
    outsider = User(name="Outsider", email="outsider@forensiqx.local", role="investigator")
    outsider.set_password(PASS)
    viewer = User(name="Viewer", email="viewer@forensiqx.local", role="viewer")
    viewer.set_password(PASS)
    db_session.add_all([owner, outsider, viewer])
    db_session.flush()

    case = InvestigationCase(
        case_number="CASE-ANL-001",
        title="Account Intrusion Analysis Case",
        description="Forensic analysis of suspicious login events.",
        priority="high",
        created_by_id=owner.id,
        assigned_investigator_id=owner.id,
    )
    db_session.add(case)
    db_session.commit()
    return owner, outsider, viewer, case


def _upload(client, token: str, case_id, filename: str, content: bytes):
    resp = client.post(
        "/api/v1/evidence/upload",
        headers=_auth_header(token),
        data={"case_id": str(case_id), "file": (io.BytesIO(content), filename)},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]["evidence"]


def test_contradiction_detective_real_conflicts_and_no_hallucination(client, db_session):
    _owner, _outsider, _viewer, case = _seed_case(db_session)
    token = _login_token(client, "lead@forensiqx.local")

    _upload(
        client,
        token,
        case.id,
        "auth.log",
        b"2026-12-29T10:15:00Z User alice login succeeded and account access authorized.\n",
    )
    _upload(
        client,
        token,
        case.id,
        "statement.txt",
        b"Alice stated her account login was unauthorized and she never logged in.\n",
    )

    resp = client.post(
        "/api/v1/analysis/contradictions",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["ai_used"] is False
    assert data["review_status"] == "pending_review"
    assert len(data["conflicts"]) >= 1
    first = data["conflicts"][0]
    assert first["source_a"]["label"] != first["source_b"]["label"]
    assert first["reason"]
    assert 0.0 <= first["confidence"] <= 1.0
    assert first["review_status"] == "pending_review"

    # Empty/unrelated case must NOT invent contradictions.
    other = InvestigationCase(
        case_number="CASE-ANL-EMPTY",
        title="Empty Case",
        created_by_id=case.created_by_id,
        assigned_investigator_id=case.created_by_id,
    )
    db_session.add(other)
    db_session.commit()
    empty_resp = client.post(
        "/api/v1/analysis/contradictions",
        headers=_auth_header(token),
        json={"case_id": str(other.id)},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.get_json()["data"]["conflicts"] == []


def test_unknowns_detector_distinguishes_missing_from_negative(client, db_session):
    _owner, _outsider, _viewer, case = _seed_case(db_session)
    token = _login_token(client, "lead@forensiqx.local")

    # Upload only a plain note with no timestamps -> flags missing logs, missing integrity check, missing timestamps.
    _upload(client, token, case.id, "note.txt", b"Brief witness note without any clock values.\n")

    resp = client.post(
        "/api/v1/analysis/unknowns",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    categories = {g["category"] for g in data["missing_information"]}
    assert "missing_evidence" in categories
    assert "missing_timestamps" in categories
    assert "unverified_claim" in categories
    assert len(data["investigative_questions"]) >= 1
    assert "negative findings" in data["negative_findings_note"].lower()


def test_alternative_explanations_always_marked_as_hypotheses(client, db_session):
    _owner, _outsider, _viewer, case = _seed_case(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    _upload(client, token, case.id, "auth.log", b"2026-12-29T10:00:00Z login ok\n")

    resp = client.post(
        "/api/v1/analysis/alternative-explanations",
        headers=_auth_header(token),
        json={"case_id": str(case.id), "incident_summary": "Unexpected off-hours login."},
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert len(data["hypotheses"]) >= 2
    for hyp in data["hypotheses"]:
        assert hyp["is_hypothesis"] is True
        assert hyp["confirmed_fact"] is False
        assert hyp["review_status"] == "pending_review"
        assert "assumptions" in hyp
        assert "missing_information" in hyp


def test_forensic_time_machine_normalizes_utc_and_tracks_uncertainty(client, db_session):
    _owner, _outsider, _viewer, case = _seed_case(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    evd = _upload(
        client,
        token,
        case.id,
        "events.log",
        b"2026-12-29T10:30:00Z File downloaded by alice\n",
    )

    resp = client.post(
        "/api/v1/analysis/timeline",
        headers=_auth_header(token),
        json={
            "case_id": str(case.id),
            "events": [
                {
                    "timestamp": "2026-12-29T15:30:00+05:30",  # 10:00:00Z
                    "description": "Email received (IST)",
                    "source": "mail_server",
                },
                {
                    "timestamp": "2026-12-29T10:20:00Z",
                    "device_clock_offset_seconds": 300,  # 5 min ahead -> 10:15:00Z
                    "description": "Login event (clock +5m fast)",
                    "source": "laptop_a",
                    "evidence_id": evd["id"],
                },
                {
                    "timestamp": "2026-12-29 11:00:00",  # unspecified tz -> uncertain
                    "description": "Password changed",
                    "source": "workstation_b",
                },
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    events = data["events"]
    assert len(events) >= 4
    # Chronological UTC order check.
    utc_values = [e["normalized_utc"] for e in events]
    assert utc_values == sorted(utc_values)

    email_evt = next(e for e in events if "Email received" in e["description"])
    assert email_evt["normalized_utc"] == "2026-12-29T10:00:00Z"
    assert "+05:30" in email_evt["local_time"]

    login_evt = next(e for e in events if "Login event" in e["description"])
    assert login_evt["normalized_utc"] == "2026-12-29T10:15:00Z"
    assert login_evt["is_uncertain_or_estimated"] is True

    pw_evt = next(e for e in events if "Password changed" in e["description"])
    assert pw_evt["is_uncertain_or_estimated"] is True
    assert pw_evt["original_timezone"] == "unspecified"
    assert "not assumed accurate" in data["clock_warning"].lower()


def test_blind_spots_detector_returns_suggestions_and_integrates_with_phase7_report(client, db_session):
    _owner, _outsider, _viewer, case = _seed_case(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    content = b"2026-12-29T10:00:00Z login ok\n"
    _upload(client, token, case.id, "copy1.log", content)
    _upload(client, token, case.id, "copy2.log", content)  # identical SHA-256

    bs_resp = client.post(
        "/api/v1/analysis/blind-spots",
        headers=_auth_header(token),
        json={
            "case_id": str(case.id),
            "investigator_notes": ["Was VPN enabled during login?"],
        },
    )
    assert bs_resp.status_code == 200
    bs_data = bs_resp.get_json()["data"]
    assert bs_data["previous_investigator_notes"] == ["Was VPN enabled during login?"]
    cats = {item["category"] for item in bs_data["blind_spots"]}
    assert "overlooked_relationship" in cats
    assert "unanswered_question" in cats
    assert "missing_investigation_step" in cats
    assert all(item["is_suggestion"] is True and item["confirmed_fact"] is False for item in bs_data["blind_spots"])

    # Phase 7 report generation must pick up Phase 6 analyses seamlessly without errors.
    rpt_resp = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    )
    assert rpt_resp.status_code == 201
    rpt_content = rpt_resp.get_json()["data"]["report"]["content"]
    assert "overlooked_relationship" in rpt_content or "blind_spot_detection" in rpt_content


def test_privacy_guardian_scan_and_non_destructive_redaction(app, client, db_session):
    _owner, _outsider, viewer_user, case = _seed_case(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    viewer_tok = _login_token(client, "viewer@forensiqx.local")

    raw_pii = (
        b"Contact alice.smith@example.com or +91 98765 43210 from 192.168.10.25.\n"
        b"PAN ABCDE1234F SSN 123-45-6789 Aadhaar 2345 6789 0123.\n"
    )
    evd = _upload(client, token, case.id, "pii_sample.txt", raw_pii)
    orig_hash = evd["sha256_hash"]

    scan_resp = client.post(
        "/api/v1/privacy/scan",
        headers=_auth_header(token),
        json={"case_id": str(case.id), "evidence_id": evd["id"]},
    )
    assert scan_resp.status_code == 200
    scan_data = scan_resp.get_json()["data"]
    assert scan_data["risk_level"] == "high"
    assert scan_data["counts_by_category"]["email"] == 1
    assert scan_data["counts_by_category"]["ip_address"] == 1
    assert scan_data["counts_by_category"]["pan_like"] == 1
    assert scan_data["counts_by_category"]["ssn_like"] == 1
    assert scan_data["counts_by_category"]["aadhaar_like"] == 1
    assert "alice.smith@example.com" not in str(scan_data)

    # Viewer cannot create redacted copies.
    assert client.post(
        "/api/v1/privacy/redact",
        headers=_auth_header(viewer_tok),
        json={"evidence_id": evd["id"]},
    ).status_code == 403

    redact_resp = client.post(
        "/api/v1/privacy/redact",
        headers=_auth_header(token),
        json={"evidence_id": evd["id"]},
    )
    assert redact_resp.status_code == 201
    rdata = redact_resp.get_json()["data"]
    assert rdata["original_modified"] is False
    assert rdata["original_integrity_verified"] is True
    assert rdata["original_sha256"] == orig_hash
    assert rdata["redacted_sha256"] != orig_hash
    assert "redacted_file_reference" not in rdata

    # Confirm redacted file in redacted/ contains placeholders and NO raw PII.
    redacted_files = list(Path(app.config["EVIDENCE_REDACTED_DIR"]).iterdir())
    assert len(redacted_files) == 1
    redacted_text = redacted_files[0].read_text(encoding="utf-8")
    assert "[REDACTED_EMAIL]" in redacted_text
    assert "alice.smith@example.com" not in redacted_text
    assert "ABCDE1234F" not in redacted_text
    assert "123-45-6789" not in redacted_text

    # Confirm original file on disk is completely unchanged.
    rec = db_session.query(EvidenceRecord).one()
    orig_path = Path(app.config["EVIDENCE_ORIGINALS_DIR"]) / rec.stored_filename
    assert hashlib.sha256(orig_path.read_bytes()).hexdigest() == orig_hash

    # Confirm audit logs never store raw PII.
    audit_text = " ".join(str(log.details) for log in db_session.query(AuditLog).all())
    assert "alice.smith@example.com" not in audit_text
    assert "ABCDE1234F" not in audit_text
    assert "123-45-6789" not in audit_text


def test_phase6_rbac_blocks_unauthorized_case_access(client, db_session):
    _owner, _outsider, _viewer, case = _seed_case(db_session)
    outsider_tok = _login_token(client, "outsider@forensiqx.local")

    for path, body in [
        ("/api/v1/analysis/contradictions", {"case_id": str(case.id)}),
        ("/api/v1/analysis/unknowns", {"case_id": str(case.id)}),
        ("/api/v1/analysis/alternative-explanations", {"case_id": str(case.id)}),
        ("/api/v1/analysis/timeline", {"case_id": str(case.id)}),
        ("/api/v1/analysis/blind-spots", {"case_id": str(case.id)}),
        ("/api/v1/privacy/scan", {"case_id": str(case.id)}),
    ]:
        resp = client.post(path, headers=_auth_header(outsider_tok), json=body)
        assert resp.status_code == 403, f"Expected 403 for {path}"


def test_phase6_mocked_ai_integration_and_phase7_privacy_inclusion(
    app, client, db_session, monkeypatch
):
    _owner, _outsider, _viewer, case = _seed_case(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    _upload(client, token, case.id, "a.log", b"2026-12-29T10:00:00Z alice@example.com login authorized\n")
    _upload(client, token, case.id, "b.txt", b"Witness claims alice login was unauthorized.\n")

    app.config["AI_PROVIDER"] = "openai"
    app.config["AI_API_KEY"] = "mock-secret-key"

    monkeypatch.setattr(
        "app.services.analysis_service.call_json_completion",
        lambda *_a, **_kw: [
            {
                "statement_a": "alice login authorized",
                "source_a": "a.log",
                "statement_b": "alice login was unauthorized",
                "source_b": "b.txt",
                "reason": "Direct conflict on authorization status.",
                "confidence": 0.91,
            }
        ],
    )
    c_resp = client.post(
        "/api/v1/analysis/contradictions",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    )
    assert c_resp.status_code == 200
    c_data = c_resp.get_json()["data"]
    assert c_data["ai_used"] is True
    assert c_data["engine"] == "ai_provider:openai"
    assert c_data["conflicts"][0]["review_status"] == "pending_review"
    assert "mock-secret-key" not in str(c_data)

    monkeypatch.setattr(
        "app.services.analysis_service.call_json_completion",
        lambda *_a, **_kw: [
            {
                "title": "Shared Account Hypothesis",
                "description": "Another user may have used alice credentials.",
                "supporting_evidence": ["a.log"],
                "contradicting_evidence": [],
                "assumptions": ["No MFA enforced"],
                "missing_information": ["MFA telemetry"],
            }
        ],
    )
    a_resp = client.post(
        "/api/v1/analysis/alternative-explanations",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    )
    assert a_resp.status_code == 200
    a_data = a_resp.get_json()["data"]
    assert a_data["ai_used"] is True
    assert a_data["hypotheses"][0]["is_hypothesis"] is True
    assert a_data["hypotheses"][0]["confirmed_fact"] is False

    # Run Privacy scan then confirm Phase 7 report includes contradictions, alternatives, and privacy findings.
    assert client.post(
        "/api/v1/privacy/scan",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    ).status_code == 200

    rpt_resp = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    )
    assert rpt_resp.status_code == 201
    content = rpt_resp.get_json()["data"]["report"]["content"]
    assert "contradiction_detection" in content
    assert "alternative_explanation" in content
    assert "privacy_scan" in content
