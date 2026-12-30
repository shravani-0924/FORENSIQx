"""Phase 7 tests: report generation, PDF/DOCX export, truth checking, translation, version diff, RBAC."""

from __future__ import annotations

import hashlib
import io

from docx import Document
from pypdf import PdfReader

from app.models import (
    AuditLog,
    EvidenceRecord,
    ForensicAnalysisResult,
    GeneratedReport,
    InvestigationCase,
    ReportTruthCheck,
    User,
)

PASS = "ForensiQx!2026"
SAMPLE_HASH = hashlib.sha256(b"evidence-alpha").hexdigest()
FAKE_HASH = "f" * 64


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login_token(client, email: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PASS})
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _seed_case_with_evidence(db_session):
    owner = User(name="Lead Inv", email="lead@forensiqx.local", role="lead_investigator")
    owner.set_password(PASS)
    viewer = User(name="Viewer", email="viewer@forensiqx.local", role="viewer")
    viewer.set_password(PASS)
    outsider = User(name="Outsider", email="outsider@forensiqx.local", role="investigator")
    outsider.set_password(PASS)
    db_session.add_all([owner, viewer, outsider])
    db_session.flush()

    case = InvestigationCase(
        case_number="CASE-RPT-001",
        title="Credential Compromise Report Case",
        description="Forensic investigation into unauthorized account login.",
        priority="high",
        created_by_id=owner.id,
        assigned_investigator_id=owner.id,
    )
    other_case = InvestigationCase(
        case_number="CASE-RPT-002",
        title="Separate Case",
        created_by_id=outsider.id,
        assigned_investigator_id=outsider.id,
    )
    db_session.add_all([case, other_case])
    db_session.flush()

    evd = EvidenceRecord(
        case_id=case.id,
        uploaded_by_id=owner.id,
        original_filename="auth.log",
        stored_filename="rpt-evd-001.log",
        file_type="log",
        mime_type="text/plain",
        file_size=14,
        sha256_hash=SAMPLE_HASH,
        storage_path="originals/rpt-evd-001.log",
        status="verified",
    )
    analysis = ForensicAnalysisResult(
        case_id=case.id,
        evidence_id=evd.id,
        analysis_type="contradiction_detection",
        result={"conflicts": 1},
        confidence=0.75,
        findings=[{"detail": "Login timestamp conflicts with witness claim"}],
        evidence_references=[{"evidence_id": str(evd.id)}],
        created_by_id=owner.id,
    )
    db_session.add_all([evd, analysis])
    db_session.commit()
    return owner, viewer, outsider, case, other_case, evd


def test_report_generation_sections_and_versioning(client, db_session):
    _owner, _viewer, _outsider, case, _other_case, evd = _seed_case_with_evidence(db_session)
    token = _login_token(client, "lead@forensiqx.local")

    r1 = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    )
    assert r1.status_code == 201
    data1 = r1.get_json()["data"]
    rpt1 = data1["report"]
    assert rpt1["version"] == 1
    assert rpt1["status"] == "draft"
    assert rpt1["language"] == "en"
    assert data1["generation_info"]["ai_used"] is False

    content = rpt1["content"]
    for heading in (
        "## 1. Case Information",
        "## 2. Investigation Summary",
        "## 3. Evidence Inventory",
        "## 4. Evidence SHA-256 Hashes",
        "## 5. Timeline of Events",
        "## 6. Contradictions Identified",
        "## 7. Missing Information",
        "## 8. Alternative Explanations",
        "## 9. Findings and Limitations",
        "## 10. Investigator Review Section",
    ):
        assert heading in content
    assert SAMPLE_HASH in content
    assert "auth.log" in content
    assert str(evd.id) in content
    assert "Login timestamp conflicts" in content

    # Generating again creates v2 linked to v1 without overwriting v1.
    r2 = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={
            "case_id": str(case.id),
            "custom_summary": "Updated summary after reviewing EVD-001.",
        },
    )
    assert r2.status_code == 201
    rpt2 = r2.get_json()["data"]["report"]
    assert rpt2["version"] == 2
    assert rpt2["parent_report_id"] == rpt1["id"]

    # Primary report generation requires English first.
    bad_lang = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={"case_id": str(case.id), "language": "hi"},
    )
    assert bad_lang.status_code == 400


def test_report_pdf_and_docx_export(client, db_session):
    _owner, _viewer, _outsider, case, _other_case, _evd = _seed_case_with_evidence(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    rpt_id = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    ).get_json()["data"]["report"]["id"]

    pdf_resp = client.get(
        f"/api/v1/reports/{rpt_id}/download?format=pdf",
        headers=_auth_header(token),
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data.startswith(b"%PDF-")
    assert pdf_resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert "attachment" in pdf_resp.headers.get("Content-Disposition", "")
    pdf_reader = PdfReader(io.BytesIO(pdf_resp.data))
    assert len(pdf_reader.pages) >= 1

    docx_resp = client.get(
        f"/api/v1/reports/{rpt_id}/download?format=docx",
        headers=_auth_header(token),
    )
    assert docx_resp.status_code == 200
    assert docx_resp.data.startswith(b"PK\x03\x04")
    doc = Document(io.BytesIO(docx_resp.data))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "CASE-RPT-001" in full_text
    assert SAMPLE_HASH in full_text

    bad_fmt = client.get(
        f"/api/v1/reports/{rpt_id}/download?format=exe",
        headers=_auth_header(token),
    )
    assert bad_fmt.status_code == 400


def test_truth_checker_flags_unsupported_claims_and_never_auto_approves(client, db_session):
    owner, _viewer, _outsider, case, _other_case, _evd = _seed_case_with_evidence(db_session)
    token = _login_token(client, "lead@forensiqx.local")

    # Insert report containing a verified fact, a hypothesis, an inference, and unsupported claims.
    report = GeneratedReport(
        case_id=case.id,
        report_title="Mixed Claims Report",
        report_type="forensic_summary",
        content=(
            "# Report\n"
            f"- Case Number: {case.case_number} linked to auth.log with SHA-256 {SAMPLE_HASH}.\n"
            f"- Fabricated hash claim referencing {FAKE_HASH}.\n"
            "- The attacker possibly used a compromised VPN credential.\n"
            "- This pattern suggests credential reuse from an external host.\n"
            "- The suspect definitely confessed guilty yesterday.\n"
        ),
        language="en",
        version=1,
        status="draft",
        generated_by_id=owner.id,
    )
    db_session.add(report)
    db_session.commit()

    resp = client.post(
        f"/api/v1/reports/{report.id}/truth-check",
        headers=_auth_header(token),
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    tc = data["truth_check"]
    assert tc["ai_used"] is False
    assert tc["engine"] == "deterministic_evidence_matcher"
    assert tc["overall_status"] == "has_unsupported_claims"
    assert tc["summary"]["unsupported_claim"] >= 2
    assert tc["summary"]["hypothesis"] >= 1
    assert tc["summary"]["inference"] >= 1
    assert tc["summary"]["supported_fact"] >= 1
    # Never automatically approved.
    assert data["report_status"] == "draft"
    db_session.refresh(report)
    assert report.status == "draft"
    assert db_session.query(ReportTruthCheck).count() == 1


def test_truth_checker_with_mocked_ai_provider(app, client, db_session, monkeypatch):
    _owner, _viewer, _outsider, case, _other_case, evd = _seed_case_with_evidence(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    rpt_id = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    ).get_json()["data"]["report"]["id"]

    app.config["AI_PROVIDER"] = "openai"
    app.config["AI_API_KEY"] = "test-key-never-exposed"
    monkeypatch.setattr(
        "app.services.report_service.call_json_completion",
        lambda *_a, **_kw: [
            {
                "original_statement": f"Case {case.case_number} references {evd.id}",
                "classification": "supported_fact",
                "evidence_references": [str(evd.id)],
                "explanation": "Verified against evidence inventory.",
                "verification_status": "verified_against_records",
                "suggested_correction": None,
            }
        ],
    )

    resp = client.post(f"/api/v1/reports/{rpt_id}/truth-check", headers=_auth_header(token))
    assert resp.status_code == 200
    tc = resp.get_json()["data"]["truth_check"]
    assert tc["ai_used"] is True
    assert tc["engine"] == "ai_provider:openai"
    assert "test-key-never-exposed" not in str(resp.get_json())


def test_translate_requires_ai_provider_and_preserves_tokens_when_mocked(
    app, client, db_session, monkeypatch
):
    _owner, _viewer, _outsider, case, _other_case, _evd = _seed_case_with_evidence(db_session)
    token = _login_token(client, "lead@forensiqx.local")
    rpt = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(token),
        json={"case_id": str(case.id)},
    ).get_json()["data"]["report"]
    rpt_id = rpt["id"]

    # Unconfigured AI provider must honestly return 503 (never fake Hindi/Marathi).
    app.config["AI_PROVIDER"] = "none"
    app.config["AI_API_KEY"] = ""
    unconf = client.post(
        f"/api/v1/reports/{rpt_id}/translate",
        headers=_auth_header(token),
        json={"target_language": "hi"},
    )
    assert unconf.status_code == 503
    assert unconf.get_json()["error"]["code"] == "AI_SERVICE_UNAVAILABLE"

    # Mock AI provider returning Hindi preserving all protected tokens.
    app.config["AI_PROVIDER"] = "gemini"
    app.config["AI_API_KEY"] = "secret-gemini-key"
    monkeypatch.setattr(
        "app.services.report_service.call_text_completion",
        lambda _sys, _usr, **_kw: rpt["content"].replace(
            "Forensic Investigation Report", "फोरेंसिक जांच रिपोर्ट"
        ),
    )

    hi_resp = client.post(
        f"/api/v1/reports/{rpt_id}/translate",
        headers=_auth_header(token),
        json={"target_language": "hi"},
    )
    assert hi_resp.status_code == 201
    hi_data = hi_resp.get_json()["data"]
    assert hi_data["original_report"]["language"] == "en"
    assert hi_data["original_report"]["content"] == rpt["content"]  # Original untouched
    assert hi_data["translated_report"]["language"] == "hi"
    assert hi_data["translated_report"]["parent_report_id"] == rpt_id
    assert hi_data["translated_report"]["status"] == "draft"
    assert hi_data["preserved_tokens_check"]["all_preserved"] is True
    assert "secret-gemini-key" not in str(hi_resp.get_json())

    # Marathi mock that drops SHA-256 hash should flag missing token.
    monkeypatch.setattr(
        "app.services.report_service.call_text_completion",
        lambda _sys, _usr, **_kw: "# मराठी अहवाल\nNo hash included here.",
    )
    mr_resp = client.post(
        f"/api/v1/reports/{rpt_id}/translate",
        headers=_auth_header(token),
        json={"target_language": "mr"},
    )
    assert mr_resp.status_code == 201
    mr_check = mr_resp.get_json()["data"]["preserved_tokens_check"]
    assert mr_check["all_preserved"] is False
    assert SAMPLE_HASH in mr_check["missing_tokens"]

    # Same-language and unsupported-language rejections.
    assert client.post(
        f"/api/v1/reports/{rpt_id}/translate",
        headers=_auth_header(token),
        json={"target_language": "en"},
    ).status_code == 400
    assert client.post(
        f"/api/v1/reports/{rpt_id}/translate",
        headers=_auth_header(token),
        json={"target_language": "fr"},
    ).status_code == 400


def test_version_history_and_report_diff(client, db_session):
    owner, _viewer, _outsider, case, other_case, _evd = _seed_case_with_evidence(db_session)
    token = _login_token(client, "lead@forensiqx.local")

    v1 = GeneratedReport(
        case_id=case.id,
        report_title="Diff Test",
        report_type="forensic_summary",
        content=(
            "# Report\n"
            "- Finding Pending\n"
            "- Evidence Missing\n"
            f"- Case Number: {case.case_number}\n"
        ),
        language="en",
        version=1,
        status="draft",
        generated_by_id=owner.id,
    )
    v2 = GeneratedReport(
        case_id=case.id,
        report_title="Diff Test",
        report_type="forensic_summary",
        content=(
            "# Report\n"
            "- Finding Approved\n"
            f"- Evidence Added: {SAMPLE_HASH}\n"
            f"- Case Number: {case.case_number}\n"
            "- New investigator note recorded.\n"
        ),
        language="en",
        version=2,
        status="in_review",
        parent_report_id=None,
        generated_by_id=owner.id,
    )
    db_session.add(v1)
    db_session.flush()
    v2.parent_report_id = v1.id
    other_rpt = GeneratedReport(
        case_id=other_case.id,
        report_title="Other Case Report",
        report_type="forensic_summary",
        content="- Unrelated content.",
        language="en",
        version=1,
        status="draft",
        generated_by_id=other_case.created_by_id,
    )
    db_session.add_all([v2, other_rpt])
    db_session.commit()

    # Version history lists v1 and v2 in order.
    hist = client.get(f"/api/v1/reports/{v2.id}/versions", headers=_auth_header(token))
    assert hist.status_code == 200
    versions = hist.get_json()["data"]["versions"]
    assert [v["version"] for v in versions] == [1, 2]

    # Compare v2 against its parent_report_id (default).
    diff_resp = client.post(
        f"/api/v1/reports/{v2.id}/compare",
        headers=_auth_header(token),
        json={},
    )
    assert diff_resp.status_code == 200
    diff = diff_resp.get_json()["data"]["diff"]
    assert diff["added_statements"] == ["New investigator note recorded."]
    assert len(diff["modified_statements"]) == 2
    assert SAMPLE_HASH in diff["changed_evidence_references"]["added"]
    assert diff["changed_verification_statuses"]["report_status_changed"] is True
    assert diff["changed_verification_statuses"]["previous_report_status"] == "draft"
    assert diff["changed_verification_statuses"]["current_report_status"] == "in_review"

    # Cross-case compare is rejected (403 because caller lacks access to other_case).
    cross = client.post(
        f"/api/v1/reports/{v2.id}/compare",
        headers=_auth_header(token),
        json={"compare_with_report_id": str(other_rpt.id)},
    )
    assert cross.status_code == 403


def test_report_rbac_and_audit_logs(client, db_session):
    _owner, _viewer, _outsider, case, _other_case, _evd = _seed_case_with_evidence(db_session)
    owner_tok = _login_token(client, "lead@forensiqx.local")
    viewer_tok = _login_token(client, "viewer@forensiqx.local")
    outsider_tok = _login_token(client, "outsider@forensiqx.local")

    # Viewer cannot generate reports.
    assert client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(viewer_tok),
        json={"case_id": str(case.id)},
    ).status_code == 403

    rpt_id = client.post(
        "/api/v1/reports/generate",
        headers=_auth_header(owner_tok),
        json={"case_id": str(case.id)},
    ).get_json()["data"]["report"]["id"]

    # Outsider cannot list, view, download, truth-check, translate, or view versions.
    assert client.get("/api/v1/reports", headers=_auth_header(outsider_tok)).get_json()["data"]["reports"] == []
    assert client.get(f"/api/v1/reports/{rpt_id}", headers=_auth_header(outsider_tok)).status_code == 403
    assert client.get(f"/api/v1/reports/{rpt_id}/download", headers=_auth_header(outsider_tok)).status_code == 403
    assert client.post(f"/api/v1/reports/{rpt_id}/truth-check", headers=_auth_header(outsider_tok)).status_code == 403
    assert client.post(
        f"/api/v1/reports/{rpt_id}/translate",
        headers=_auth_header(outsider_tok),
        json={"target_language": "hi"},
    ).status_code == 403
    assert client.get(f"/api/v1/reports/{rpt_id}/versions", headers=_auth_header(outsider_tok)).status_code == 403

    # Trigger truth-check and download as owner and verify audit entries exist.
    assert client.post(f"/api/v1/reports/{rpt_id}/truth-check", headers=_auth_header(owner_tok)).status_code == 200
    assert client.get(f"/api/v1/reports/{rpt_id}/download?format=pdf", headers=_auth_header(owner_tok)).status_code == 200

    actions = {log.action for log in db_session.query(AuditLog).all()}
    assert "REPORT_GENERATED" in actions
    assert "REPORT_TRUTH_CHECKED" in actions
    assert "REPORT_DOWNLOADED" in actions
    assert "CASE_ACCESS_DENIED" in actions
