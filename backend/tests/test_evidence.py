"""Phase 5 tests: evidence upload, validation, immutable storage, metadata, SHA-256 DNA, RBAC."""

from __future__ import annotations

import hashlib
import io
import os
import stat
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfWriter

from app import create_app
from app.extensions import db
from app.models import (
    AuditLog,
    EvidenceIntegrityCheck,
    EvidenceRecord,
    InvestigationCase,
    User,
)

PASS = "ForensiQx!2026"


def _make_pdf_bytes(title: str = "Incident Report") -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.add_metadata({"/Title": title, "/Author": "FORENSIQx Test"})
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_docx_bytes(*, include_macro: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr(
            "docProps/core.xml",
            (
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                "<dc:title>Witness Statement</dc:title>"
                "<dc:creator>Investigator</dc:creator>"
                "</cp:coreProperties>"
            ),
        )
        if include_macro:
            zf.writestr("word/vbaProject.bin", b"macro-payload")
    return buf.getvalue()


def _make_image_bytes(fmt: str) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (32, 24), color=(20, 60, 120))
    img.save(buf, format=fmt)
    return buf.getvalue()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_users_and_case(db_session):
    owner = User(name="Owner Inv", email="owner@forensiqx.local", role="lead_investigator")
    owner.set_password(PASS)
    viewer = User(name="Viewer", email="viewer@forensiqx.local", role="viewer")
    viewer.set_password(PASS)
    outsider = User(name="Outsider", email="outsider@forensiqx.local", role="investigator")
    outsider.set_password(PASS)
    db_session.add_all([owner, viewer, outsider])
    db_session.flush()

    case = InvestigationCase(
        case_number="CASE-EVD-001",
        title="Evidence Intake Case",
        created_by_id=owner.id,
        assigned_investigator_id=owner.id,
    )
    db_session.add(case)
    db_session.commit()
    return owner, viewer, outsider, case


def _login_token(client, email: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": PASS})
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _upload(client, token: str, case_id, filename: str, content: bytes, content_type: str | None = None):
    file_tuple = (io.BytesIO(content), filename, content_type) if content_type else (io.BytesIO(content), filename)
    return client.post(
        "/api/v1/evidence/upload",
        headers=_auth_header(token),
        data={"case_id": str(case_id), "file": file_tuple},
        content_type="multipart/form-data",
    )


@pytest.mark.parametrize(
    ("filename", "payload_fn", "expected_type", "expected_meta_key"),
    [
        ("report.pdf", _make_pdf_bytes, "pdf", "page_count"),
        ("statement.docx", _make_docx_bytes, "docx", "title"),
        ("notes.txt", lambda: b"Sensitive forensic note line 1\nLine 2\n", "txt", "line_count"),
        ("events.csv", lambda: b"ts,user,action\n10:00,alice,login\n", "csv", "data_row_count"),
        ("photo.jpg", lambda: _make_image_bytes("JPEG"), "jpg", "width"),
        ("scan.jpeg", lambda: _make_image_bytes("JPEG"), "jpeg", "height"),
        ("capture.png", lambda: _make_image_bytes("PNG"), "png", "format"),
        ("export.json", lambda: b'{"event":"login","ok":true}', "json", "key_count"),
        ("auth.log", lambda: b"2026-12-29T10:00:00Z sshd login ok\n", "log", "line_count"),
    ],
)
def test_supported_evidence_uploads_and_metadata(
    app, client, db_session, filename, payload_fn, expected_type, expected_meta_key
):
    _owner, _viewer, _outsider, case = _seed_users_and_case(db_session)
    token = _login_token(client, "owner@forensiqx.local")
    content = payload_fn()
    expected_sha256 = hashlib.sha256(content).hexdigest()

    resp = _upload(client, token, case.id, filename, content)
    assert resp.status_code == 201, resp.get_json()
    evd = resp.get_json()["data"]["evidence"]
    assert evd["file_type"] == expected_type
    assert evd["file_size"] == len(content)
    assert evd["sha256_hash"] == expected_sha256
    assert evd["is_original_immutable"] is True
    assert "storage_path" not in evd
    assert "stored_filename" not in evd
    assert evd["metadata"]["status"] == "extracted"
    assert expected_meta_key in evd["metadata"]["details"]

    # Confirm original and working copies both exist separately.
    record = db_session.query(EvidenceRecord).one()
    orig_path = Path(app.config["EVIDENCE_ORIGINALS_DIR"]) / record.stored_filename
    work_path = Path(app.config["EVIDENCE_WORKING_DIR"]) / record.stored_filename
    assert orig_path.is_file()
    assert work_path.is_file()
    assert orig_path != work_path


def test_unsupported_extensions_and_path_traversal_rejected(app, client, db_session):
    from app.errors import ValidationError
    from app.services.evidence_service import resolve_storage_path, sanitize_original_filename

    _owner, _viewer, _outsider, case = _seed_users_and_case(db_session)
    token = _login_token(client, "owner@forensiqx.local")

    for bad_name, content in [
        ("malware.exe", b"MZ\x90\x00binary"),
        ("script.sh", b"#!/bin/bash\necho hi"),
        ("page.html", b"<script>alert(1)</script>"),
        ("vector.svg", b"<svg></svg>"),
        ("archive.zip", b"PK\x03\x04"),
        ("../../escape.txt", b"hello"),
    ]:
        resp = _upload(client, token, case.id, bad_name, content)
        assert resp.status_code == 400, f"Expected 400 for {bad_name}, got {resp.status_code}"

    # Direct unit tests for backslash traversal and null-byte filenames
    # (Werkzeug's multipart parser unescapes raw '\e' before Flask sees the filename).
    for traversal in (r"..\escape.log", "../../escape.txt", "bad\x00.txt"):
        with pytest.raises(ValidationError):
            sanitize_original_filename(traversal)

    base_dir = Path(app.config["EVIDENCE_ORIGINALS_DIR"])
    for bad_stored in (r"..\escape.log", "../escape.txt", "/abs/path.log"):
        with pytest.raises(ValidationError):
            resolve_storage_path(base_dir, bad_stored)

    # Empty file rejected.
    assert _upload(client, token, case.id, "empty.txt", b"").status_code == 400
    assert db_session.query(EvidenceRecord).count() == 0

    # Even if a multipart parser strips '\' into '..escape.log', server stores by UUID inside originals/.
    safe_resp = _upload(client, token, case.id, r"..\escape.log", b"safe log line\n")
    assert safe_resp.status_code == 201
    stored = db_session.query(EvidenceRecord).one()
    assert ".." not in stored.stored_filename
    assert "\\" not in stored.stored_filename
    assert (base_dir / stored.stored_filename).resolve().is_relative_to(base_dir.resolve())


def test_invalid_file_signatures_rejected(client, db_session):
    _owner, _viewer, _outsider, case = _seed_users_and_case(db_session)
    token = _login_token(client, "owner@forensiqx.local")

    bad_samples = [
        ("fake.pdf", b"MZ\x90\x00not-a-pdf"),
        ("fake.png", b"not-a-png-header"),
        ("fake.jpg", b"not-a-jpeg-header"),
        ("broken.json", b"{invalid json"),
        ("macro.docx", _make_docx_bytes(include_macro=True)),
        ("fake.txt", b"#!/bin/sh\nrm -rf /"),
        ("binary.log", b"abc\x00def"),
    ]
    for name, content in bad_samples:
        resp = _upload(client, token, case.id, name, content)
        assert resp.status_code == 400, f"Expected 400 for invalid signature {name}"

    assert db_session.query(EvidenceRecord).count() == 0


def test_oversized_upload_rejected(tmp_path):
    tiny_app = create_app(
        "testing",
        overrides={
            "MAX_UPLOAD_SIZE_MB": 1,
            "MAX_CONTENT_LENGTH": 1024,  # 1 KiB cap for test
            "EVIDENCE_STORAGE_ROOT": tmp_path / "storage",
            "EVIDENCE_ORIGINALS_DIR": tmp_path / "storage" / "originals",
            "EVIDENCE_WORKING_DIR": tmp_path / "storage" / "working",
            "EVIDENCE_REDACTED_DIR": tmp_path / "storage" / "redacted",
        },
    )
    with tiny_app.app_context():
        db.create_all()
        try:
            _owner, _viewer, _outsider, case = _seed_users_and_case(db.session)
            tc = tiny_app.test_client()
            token = _login_token(tc, "owner@forensiqx.local")
            resp = _upload(tc, token, case.id, "big.txt", b"A" * 4096)
            assert resp.status_code == 413
            assert db.session.query(EvidenceRecord).count() == 0
        finally:
            db.session.remove()
            db.drop_all()
            db.engine.dispose()


def test_duplicate_filenames_and_original_immutability(app, client, db_session):
    _owner, _viewer, _outsider, case = _seed_users_and_case(db_session)
    token = _login_token(client, "owner@forensiqx.local")

    first_bytes = b"First version of log evidence\n"
    second_bytes = b"Second version of log evidence with extra data\n"

    r1 = _upload(client, token, case.id, "access.log", first_bytes)
    r2 = _upload(client, token, case.id, "access.log", second_bytes)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.get_json()["data"]["evidence"]["id"] != r2.get_json()["data"]["evidence"]["id"]

    rec1 = db_session.query(EvidenceRecord).filter_by(sha256_hash=hashlib.sha256(first_bytes).hexdigest()).one()
    rec2 = db_session.query(EvidenceRecord).filter_by(sha256_hash=hashlib.sha256(second_bytes).hexdigest()).one()
    assert rec1.stored_filename != rec2.stored_filename

    # Modifying working copy must NOT affect original file or its integrity check.
    work1 = Path(app.config["EVIDENCE_WORKING_DIR"]) / rec1.stored_filename
    work1.write_bytes(b"modified working copy")

    integrity = client.get(f"/api/v1/evidence/{rec1.id}/integrity", headers=_auth_header(token))
    assert integrity.status_code == 200
    assert integrity.get_json()["data"]["integrity_status"] == "MATCH"


def test_integrity_match_mismatch_missing_and_error(app, client, db_session, monkeypatch):
    _owner, _viewer, _outsider, case = _seed_users_and_case(db_session)
    token = _login_token(client, "owner@forensiqx.local")

    original = b"Immutable forensic evidence payload\n"
    up = _upload(client, token, case.id, "dna.log", original)
    evd_id = up.get_json()["data"]["evidence"]["id"]
    record = db_session.query(EvidenceRecord).one()
    orig_path = Path(app.config["EVIDENCE_ORIGINALS_DIR"]) / record.stored_filename

    # 1. MATCH
    r_match = client.get(f"/api/v1/evidence/{evd_id}/integrity", headers=_auth_header(token))
    assert r_match.status_code == 200
    d_match = r_match.get_json()["data"]
    assert d_match["integrity_status"] == "MATCH"
    assert d_match["original_hash"] == d_match["current_hash"]
    assert "authenticity" in d_match["disclaimer"].lower()

    # 2. MISMATCH (simulate external tampering on disk)
    os.chmod(orig_path, stat.S_IRUSR | stat.S_IWUSR)
    orig_path.write_bytes(b"TAMPERED BYTES")
    r_mismatch = client.get(f"/api/v1/evidence/{evd_id}/integrity", headers=_auth_header(token))
    assert r_mismatch.status_code == 200
    d_mismatch = r_mismatch.get_json()["data"]
    assert d_mismatch["integrity_status"] == "MISMATCH"
    assert d_mismatch["original_hash"] != d_mismatch["current_hash"]

    # 3. FILE_MISSING
    orig_path.unlink()
    r_missing = client.get(f"/api/v1/evidence/{evd_id}/integrity", headers=_auth_header(token))
    assert r_missing.status_code == 200
    assert r_missing.get_json()["data"]["integrity_status"] == "FILE_MISSING"
    assert r_missing.get_json()["data"]["current_hash"] is None

    # 4. VERIFICATION_ERROR (simulate I/O error)
    orig_path.write_bytes(original)
    monkeypatch.setattr(
        "app.services.evidence_service.calculate_sha256_file",
        lambda _p: (_ for _ in ()).throw(OSError("disk read error")),
    )
    r_err = client.get(f"/api/v1/evidence/{evd_id}/integrity", headers=_auth_header(token))
    assert r_err.status_code == 200
    assert r_err.get_json()["data"]["integrity_status"] == "VERIFICATION_ERROR"

    assert db_session.query(EvidenceIntegrityCheck).count() == 4


def test_download_permissions_case_scoping_and_audit_logs(client, db_session):
    _owner, viewer, outsider, case = _seed_users_and_case(db_session)
    owner_tok = _login_token(client, "owner@forensiqx.local")
    viewer_tok = _login_token(client, "viewer@forensiqx.local")
    outsider_tok = _login_token(client, "outsider@forensiqx.local")

    # Viewer cannot upload evidence (RBAC).
    assert _upload(client, viewer_tok, case.id, "note.txt", b"no").status_code == 403

    # Outsider investigator cannot upload to a case they are not assigned to.
    assert _upload(client, outsider_tok, case.id, "note.txt", b"no").status_code == 403

    payload = b"CONFIDENTIAL EVIDENCE BODY 12345"
    evd_id = _upload(client, owner_tok, case.id, "secret.txt", payload).get_json()["data"]["evidence"]["id"]

    # Outsider cannot list, view, download, or verify integrity.
    assert client.get("/api/v1/evidence", headers=_auth_header(outsider_tok)).get_json()["data"]["evidence"] == []
    assert client.get(f"/api/v1/evidence?case_id={case.id}", headers=_auth_header(outsider_tok)).status_code == 403
    assert client.get(f"/api/v1/evidence/{evd_id}", headers=_auth_header(outsider_tok)).status_code == 403
    assert client.get(f"/api/v1/evidence/{evd_id}/download", headers=_auth_header(outsider_tok)).status_code == 403
    assert client.get(f"/api/v1/evidence/{evd_id}/integrity", headers=_auth_header(outsider_tok)).status_code == 403

    # Owner can list, view, and download safely as attachment.
    assert len(client.get("/api/v1/evidence", headers=_auth_header(owner_tok)).get_json()["data"]["evidence"]) == 1
    detail = client.get(f"/api/v1/evidence/{evd_id}", headers=_auth_header(owner_tok))
    assert detail.status_code == 200
    assert "storage_path" not in detail.get_json()["data"]["evidence"]

    dl = client.get(f"/api/v1/evidence/{evd_id}/download", headers=_auth_header(owner_tok))
    assert dl.status_code == 200
    assert dl.data == payload
    assert "attachment" in dl.headers.get("Content-Disposition", "")
    assert dl.headers.get("X-Content-Type-Options") == "nosniff"
    assert dl.mimetype == "application/octet-stream"

    # Audit logs exist and never leak file contents.
    actions = {log.action for log in db_session.query(AuditLog).all()}
    assert "EVIDENCE_UPLOADED" in actions
    assert "EVIDENCE_DOWNLOADED" in actions
    assert "CASE_ACCESS_DENIED" in actions
    all_details = " ".join(str(log.details) for log in db_session.query(AuditLog).all())
    assert "CONFIDENTIAL EVIDENCE BODY 12345" not in all_details


def test_database_rollback_cleans_up_staged_files(app, client, db_session, monkeypatch):
    _owner, _viewer, _outsider, case = _seed_users_and_case(db_session)
    token = _login_token(client, "owner@forensiqx.local")

    def _fail_commit():
        raise RuntimeError("simulated db commit failure")

    monkeypatch.setattr(db.session, "commit", _fail_commit)

    resp = _upload(client, token, case.id, "rollback.txt", b"should be cleaned up\n")
    assert resp.status_code == 500

    assert list(Path(app.config["EVIDENCE_ORIGINALS_DIR"]).iterdir()) == []
    assert list(Path(app.config["EVIDENCE_WORKING_DIR"]).iterdir()) == []
    assert db_session.query(EvidenceRecord).count() == 0
