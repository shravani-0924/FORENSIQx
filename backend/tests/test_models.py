"""Phase 3 tests: SQLAlchemy models, constraints, relationships, transactions, and migrations."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from flask_migrate import downgrade as migrate_downgrade
from flask_migrate import upgrade as migrate_upgrade
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable

from app import create_app
from app.extensions import db
from app.models import (
    AuditLog,
    EvidenceRecord,
    ForensicAnalysisResult,
    GeneratedReport,
    InvestigationCase,
    User,
)

SAMPLE_SHA256 = "a" * 64
SECOND_SHA256 = "b" * 64


def _make_user(
    *,
    name: str = "Asha Kulkarni",
    email: str = "asha@forensiqx.local",
    role: str = "investigator",
    password: str = "StrongPass!2026",
) -> User:
    user = User(name=name, email=email, role=role)
    user.set_password(password)
    return user


def _make_case(
    creator: User,
    *,
    case_number: str = "CASE-2026-0001",
    title: str = "Unauthorized Access Investigation",
    assigned_investigator: User | None = None,
    priority: str = "high",
) -> InvestigationCase:
    return InvestigationCase(
        case_number=case_number,
        title=title,
        description="Initial forensic intake for account compromise.",
        priority=priority,
        created_by_id=creator.id,
        assigned_investigator_id=assigned_investigator.id if assigned_investigator else None,
    )


def _make_evidence(
    case: InvestigationCase,
    uploader: User,
    *,
    stored_filename: str = "evd-001.bin",
    sha256_hash: str = SAMPLE_SHA256,
    file_size: int = 2048,
) -> EvidenceRecord:
    return EvidenceRecord(
        case_id=case.id,
        uploaded_by_id=uploader.id,
        original_filename="auth.log",
        stored_filename=stored_filename,
        file_type="log",
        mime_type="text/plain",
        file_size=file_size,
        sha256_hash=sha256_hash,
        storage_path=f"storage/originals/{stored_filename}",
    )


def test_user_creation_and_password_hashing(db_session):
    user = _make_user(email="  Lead.Inv@ForensiQx.LOCAL  ", role="lead_investigator")
    db_session.add(user)
    db_session.commit()

    fetched = db_session.get(User, user.id)
    assert fetched is not None
    assert isinstance(fetched.id, uuid.UUID)
    assert fetched.email == "lead.inv@forensiqx.local"
    assert fetched.account_status == "active"
    assert fetched.password_hash != "StrongPass!2026"
    assert fetched.password_hash.startswith("scrypt:")
    assert fetched.check_password("StrongPass!2026") is True
    assert fetched.check_password("WrongPassword") is False
    assert "password_hash" not in fetched.to_dict()
    assert fetched.created_at.tzinfo == timezone.utc
    assert fetched.updated_at.tzinfo == timezone.utc


def test_user_validation_rejects_bad_password_and_email(db_session):
    user = User(name="Test User", email="valid@forensiqx.local")
    with pytest.raises(ValueError, match="at least 8 characters"):
        user.set_password("short")
    with pytest.raises(ValueError, match="Invalid email"):
        User(name="Bad Email", email="not-an-email", password_hash="scrypt:dummy")


def test_unique_email_constraint(db_session):
    db_session.add(_make_user(email="dup@forensiqx.local"))
    db_session.commit()

    db_session.add(_make_user(name="Second", email="DUP@forensiqx.local"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_unique_case_number_constraint(db_session):
    user = _make_user()
    db_session.add(user)
    db_session.flush()

    db_session.add(_make_case(user, case_number="case-2026-0099"))
    db_session.commit()

    db_session.add(_make_case(user, case_number="CASE-2026-0099", title="Duplicate"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_foreign_key_integrity_enforced_on_sqlite(db_session):
    bogus_user_id = uuid.uuid4()
    case = InvestigationCase(
        case_number="CASE-FK-0001",
        title="Orphan Case",
        created_by_id=bogus_user_id,
    )
    db_session.add(case)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    user = _make_user()
    db_session.add(user)
    db_session.flush()
    valid_case = _make_case(user, case_number="CASE-FK-0002")
    db_session.add(valid_case)
    db_session.flush()
    evd = _make_evidence(valid_case, user)
    db_session.add(evd)
    db_session.commit()

    # ON DELETE RESTRICT prevents deleting a case that still owns evidence records.
    db_session.delete(valid_case)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_case_evidence_relationships(db_session):
    creator = _make_user(name="Lead", email="lead@forensiqx.local", role="lead_investigator")
    assignee = _make_user(name="Inv", email="inv@forensiqx.local", role="investigator")
    db_session.add_all([creator, assignee])
    db_session.flush()

    case = _make_case(creator, assigned_investigator=assignee)
    db_session.add(case)
    db_session.flush()

    evd = _make_evidence(case, assignee)
    db_session.add(evd)
    db_session.commit()

    db_session.expire_all()
    loaded_case = db_session.get(InvestigationCase, case.id)
    assert loaded_case.creator.email == "lead@forensiqx.local"
    assert loaded_case.assigned_investigator.email == "inv@forensiqx.local"
    assert len(loaded_case.evidence_records) == 1
    assert loaded_case.evidence_records[0].is_original_immutable is True
    assert loaded_case.evidence_records[0].uploaded_by.email == "inv@forensiqx.local"
    assert loaded_case.evidence_records[0].uploaded_at.tzinfo == timezone.utc
    assert len(db_session.get(User, creator.id).created_cases) == 1
    assert len(db_session.get(User, assignee.id).assigned_cases) == 1


def test_evidence_validation_rejects_invalid_sha256_and_size(db_session):
    user = _make_user()
    db_session.add(user)
    db_session.flush()
    case = _make_case(user)
    db_session.add(case)
    db_session.flush()

    with pytest.raises(ValueError, match="sha256_hash"):
        _make_evidence(case, user, sha256_hash="not-a-sha256")
    with pytest.raises(ValueError, match="non-negative"):
        _make_evidence(case, user, file_size=-1)


def test_case_report_relationships_and_version_history(db_session):
    user = _make_user()
    db_session.add(user)
    db_session.flush()
    case = _make_case(user)
    db_session.add(case)
    db_session.flush()

    v1 = GeneratedReport(
        case_id=case.id,
        report_title="Forensic Summary",
        report_type="forensic_summary",
        content="Initial draft content.",
        language="en",
        version=1,
        status="draft",
        generated_by_id=user.id,
    )
    db_session.add(v1)
    db_session.flush()

    v2 = GeneratedReport(
        case_id=case.id,
        report_title="Forensic Summary",
        report_type="forensic_summary",
        content="Revised draft content with EVD-001.",
        language="en",
        version=2,
        status="in_review",
        parent_report_id=v1.id,
        generated_by_id=user.id,
    )
    hi_v1 = GeneratedReport(
        case_id=case.id,
        report_title="फोरेंसिक सारांश",
        report_type="forensic_summary",
        content="प्रारंभिक मसौदा सामग्री।",
        language="hi",
        version=1,
        status="draft",
        parent_report_id=v1.id,
        generated_by_id=user.id,
    )
    db_session.add_all([v2, hi_v1])
    db_session.commit()

    assert len(case.reports) == 3
    assert v2.parent_report.id == v1.id
    assert len(v1.child_versions) == 2

    # Duplicate (case_id, report_type, language, version) must fail.
    dup = GeneratedReport(
        case_id=case.id,
        report_title="Duplicate v1",
        report_type="forensic_summary",
        content="Should not overwrite v1.",
        language="en",
        version=1,
        generated_by_id=user.id,
    )
    db_session.add(dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    with pytest.raises(ValueError, match="Invalid language"):
        GeneratedReport(
            case_id=case.id,
            report_title="Unsupported Lang",
            report_type="forensic_summary",
            content="text",
            language="fr",
            version=1,
            generated_by_id=user.id,
        )


def test_forensic_analysis_result_json_and_constraints(db_session):
    user = _make_user()
    db_session.add(user)
    db_session.flush()
    case = _make_case(user)
    db_session.add(case)
    db_session.flush()
    evd = _make_evidence(case, user, stored_filename="evd-analysis.log", sha256_hash=SECOND_SHA256)
    db_session.add(evd)
    db_session.flush()

    analysis = ForensicAnalysisResult(
        case_id=case.id,
        evidence_id=evd.id,
        analysis_type="contradiction_detection",
        result={"conflicts_found": 1, "ai_provider": "none"},
        confidence=0.82,
        findings=[{"summary": "Login time conflicts with witness statement"}],
        evidence_references=[{"evidence_id": str(evd.id), "line": 42}],
        created_by_id=user.id,
    )
    db_session.add(analysis)
    db_session.commit()

    fetched = db_session.get(ForensicAnalysisResult, analysis.id)
    assert fetched.review_status == "pending_review"
    assert fetched.case.id == case.id
    assert fetched.evidence.id == evd.id
    assert fetched.created_by.id == user.id
    assert fetched.result["conflicts_found"] == 1
    assert fetched.findings[0]["summary"].startswith("Login time")
    assert fetched.evidence_references[0]["line"] == 42
    assert fetched.created_at.tzinfo == timezone.utc

    with pytest.raises(ValueError, match="between 0.0 and 1.0"):
        ForensicAnalysisResult(
            case_id=case.id,
            analysis_type="privacy_scan",
            confidence=1.5,
            created_by_id=user.id,
        )


def test_audit_log_creation_and_secret_redaction(db_session):
    user = _make_user()
    db_session.add(user)
    db_session.flush()
    case = _make_case(user)
    db_session.add(case)
    db_session.flush()

    entry = AuditLog(
        user_id=user.id,
        case_id=case.id,
        action="CASE_CREATED",
        entity_type="investigation_case",
        entity_id=str(case.id),
        details={
            "case_number": case.case_number,
            "password": "should-never-be-stored",
            "totp": "123456",
            "nested": [
                {"handover_code": "SECRET-CODE-99", "note": "Bearer eyJhbGciOiJIUzI1NiJ9.a.b"}
            ],
        },
        ip_address="2001:db8::1",
    )
    anon_entry = AuditLog(
        user_id=None,
        case_id=None,
        action="LOGIN_FAILED",
        entity_type="auth",
        details={"reason": "invalid_credentials"},
        ip_address="192.0.2.10",
    )
    db_session.add_all([entry, anon_entry])
    db_session.commit()

    fetched = db_session.get(AuditLog, entry.id)
    assert fetched.user.id == user.id
    assert fetched.case.id == case.id
    assert fetched.details["case_number"] == case.case_number
    assert fetched.details["password"] == "[REDACTED]"
    assert fetched.details["totp"] == "[REDACTED]"
    assert fetched.details["nested"][0]["handover_code"] == "[REDACTED]"
    assert "eyJhbGciOiJIUzI1NiJ9" not in fetched.details["nested"][0]["note"]
    assert fetched.timestamp.tzinfo == timezone.utc

    fetched_anon = db_session.get(AuditLog, anon_entry.id)
    assert fetched_anon.user_id is None
    assert fetched_anon.case_id is None


def test_utc_timestamp_normalization(db_session):
    ist = timezone(timedelta(hours=5, minutes=30))
    local_time = datetime(2026, 12, 29, 15, 30, 0, tzinfo=ist)  # 10:00:00 UTC

    user = _make_user()
    user.last_login_at = local_time
    db_session.add(user)
    db_session.commit()

    db_session.expire_all()
    fetched = db_session.get(User, user.id)
    assert fetched.last_login_at.tzinfo == timezone.utc
    assert fetched.last_login_at.hour == 10
    assert fetched.last_login_at.minute == 0


def test_transaction_rollback_leaves_no_partial_writes(db_session):
    user = _make_user(email="rollback@forensiqx.local")
    db_session.add(user)
    db_session.flush()

    bad_case = InvestigationCase(
        case_number="CASE-RB-0001",
        title="Rolled Back Case",
        created_by_id=uuid.uuid4(),  # invalid FK
    )
    db_session.add(bad_case)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    assert db_session.query(User).filter_by(email="rollback@forensiqx.local").first() is None
    assert db_session.query(InvestigationCase).count() == 0


def test_postgresql_ddl_compilation():
    """Verify models compile cleanly to PostgreSQL UUID, JSONB, and TIMESTAMPTZ."""
    pg_dialect = postgresql.dialect()
    analysis_ddl = str(CreateTable(ForensicAnalysisResult.__table__).compile(dialect=pg_dialect))
    user_ddl = str(CreateTable(User.__table__).compile(dialect=pg_dialect))
    assert "JSONB" in analysis_ddl
    assert "UUID" in analysis_ddl
    assert "TIMESTAMP WITH TIME ZONE" in user_ddl


def test_migration_upgrade_and_downgrade_cycle(tmp_path):
    """Run Alembic upgrade -> verify schema -> downgrade base -> upgrade head on SQLite."""
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    mig_app = create_app(
        "testing",
        overrides={
            "SQLALCHEMY_DATABASE_URI": db_url,
            "EVIDENCE_STORAGE_ROOT": tmp_path / "storage",
            "EVIDENCE_ORIGINALS_DIR": tmp_path / "storage" / "originals",
            "EVIDENCE_WORKING_DIR": tmp_path / "storage" / "working",
            "EVIDENCE_REDACTED_DIR": tmp_path / "storage" / "redacted",
        },
    )

    expected_tables = {
        "users",
        "investigation_cases",
        "evidence_records",
        "evidence_metadata",
        "evidence_integrity_checks",
        "forensic_analysis_results",
        "generated_reports",
        "report_truth_checks",
        "audit_logs",
        "mfa_credentials",
        "mfa_recovery_codes",
        "revoked_tokens",
        "password_reset_tokens",
    }

    with mig_app.app_context():
        migrate_upgrade(revision="head")
        engine = create_engine(db_url)
        try:
            tables = set(inspect(engine).get_table_names())
            assert expected_tables.issubset(tables)
            with engine.connect() as conn:
                rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
                assert rev == "43dae75d2737"
        finally:
            engine.dispose()

        migrate_downgrade(revision="base")
        engine = create_engine(db_url)
        try:
            tables_after_down = set(inspect(engine).get_table_names())
            assert expected_tables.isdisjoint(tables_after_down)
        finally:
            engine.dispose()

        migrate_upgrade(revision="head")
        engine = create_engine(db_url)
        try:
            tables_after_reup = set(inspect(engine).get_table_names())
            assert expected_tables.issubset(tables_after_reup)
        finally:
            engine.dispose()

        db.session.remove()
        db.engine.dispose()
