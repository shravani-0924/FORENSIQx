"""Phase 4 tests: authentication, JWT lifecycle, MFA (TOTP + recovery codes), RBAC, rate limiting."""

from __future__ import annotations

from datetime import timedelta

import pyotp
import pytest

from app import create_app
from app.extensions import db, limiter
from app.models import (
    AuditLog,
    InvestigationCase,
    MFACredential,
    MFARecoveryCode,
    PasswordResetToken,
    RevokedToken,
    User,
)
from app.models.base import utc_now
from app.services.auth_service import (
    MFA_MAX_FAILED_ATTEMPTS,
    issue_password_reset_token,
)

STRONG_PASS = "ForensiQx!2026"
NEW_STRONG_PASS = "UpdatedKey#2026"


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client, name="Riya Sharma", email="riya@forensiqx.local", password=STRONG_PASS):
    return client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )


def _login(client, email="riya@forensiqx.local", password=STRONG_PASS):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


def _create_user_with_role(db_session, *, name, email, role, password=STRONG_PASS, status="active"):
    user = User(name=name, email=email, role=role, account_status=status)
    user.set_password(password)
    db_session.add(user)
    db_session.commit()
    return user


def _enable_mfa_for_logged_in_user(client, access_token):
    setup_resp = client.post("/api/v1/auth/mfa/setup", headers=_auth_header(access_token))
    assert setup_resp.status_code == 200
    secret = setup_resp.get_json()["data"]["secret"]
    totp = pyotp.TOTP(secret)
    verify_resp = client.post(
        "/api/v1/auth/mfa/verify-setup",
        headers=_auth_header(access_token),
        json={"code": totp.now()},
    )
    assert verify_resp.status_code == 200
    recovery_codes = verify_resp.get_json()["data"]["recovery_codes"]
    return secret, recovery_codes


def test_register_success_and_privilege_escalation_blocked(client, db_session):
    resp = _register(client)
    assert resp.status_code == 201
    user_data = resp.get_json()["data"]["user"]
    assert user_data["email"] == "riya@forensiqx.local"
    assert user_data["role"] == "viewer"
    assert user_data["mfa_enabled"] is False
    assert "password_hash" not in user_data

    stored = db_session.query(User).filter_by(email="riya@forensiqx.local").first()
    assert stored.password_hash.startswith("scrypt:")
    assert stored.password_hash != STRONG_PASS

    # Attempt privilege escalation via registration payload.
    esc = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Attacker",
            "email": "attacker@forensiqx.local",
            "password": STRONG_PASS,
            "role": "admin",
        },
    )
    assert esc.status_code == 400
    assert esc.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_register_duplicate_email_rejected(client, db_session):
    assert _register(client, email="dup@forensiqx.local").status_code == 201
    resp = _register(client, name="Other", email="DUP@forensiqx.local")
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "CONFLICT"


def test_input_validation_rejects_weak_password_and_bad_email(client, db_session):
    bad_email = _register(client, email="not-an-email")
    assert bad_email.status_code == 400

    weak_pw = _register(client, email="weak@forensiqx.local", password="simplepassword")
    assert weak_pw.status_code == 400

    non_json = client.post("/api/v1/auth/login", data="not json", content_type="text/plain")
    assert non_json.status_code == 400


def test_login_success_failure_and_inactive_account(client, db_session):
    _register(client)

    ok = _login(client)
    assert ok.status_code == 200
    data = ok.get_json()["data"]
    assert data["mfa_required"] is False
    assert data["access_token"]
    assert data["refresh_token"]
    assert "password_hash" not in data["user"]

    bad_pw = _login(client, password="WrongPassword!1")
    assert bad_pw.status_code == 401
    assert bad_pw.get_json()["error"]["code"] == "INVALID_CREDENTIALS"

    unknown = _login(client, email="nobody@forensiqx.local")
    assert unknown.status_code == 401
    assert unknown.get_json()["error"]["code"] == "INVALID_CREDENTIALS"

    _create_user_with_role(
        db_session,
        name="Locked User",
        email="locked@forensiqx.local",
        role="investigator",
        status="locked",
    )
    locked = _login(client, email="locked@forensiqx.local")
    assert locked.status_code == 403
    assert locked.get_json()["error"]["code"] == "ACCOUNT_INACTIVE"


def test_jwt_me_refresh_rotation_and_logout_revocation(client, db_session):
    _register(client)
    tokens = _login(client).get_json()["data"]
    access_1 = tokens["access_token"]
    refresh_1 = tokens["refresh_token"]

    me_resp = client.get("/api/v1/auth/me", headers=_auth_header(access_1))
    assert me_resp.status_code == 200
    assert me_resp.get_json()["data"]["user"]["email"] == "riya@forensiqx.local"

    # Refresh token cannot be used as an access token on /me.
    bad_use = client.get("/api/v1/auth/me", headers=_auth_header(refresh_1))
    assert bad_use.status_code in {401, 422}

    # Rotate refresh token.
    refresh_resp = client.post("/api/v1/auth/refresh", headers=_auth_header(refresh_1))
    assert refresh_resp.status_code == 200
    new_tokens = refresh_resp.get_json()["data"]
    access_2 = new_tokens["access_token"]
    refresh_2 = new_tokens["refresh_token"]
    assert access_2 and refresh_2

    # Reusing the old rotated refresh token must fail with TOKEN_REVOKED.
    reused = client.post("/api/v1/auth/refresh", headers=_auth_header(refresh_1))
    assert reused.status_code == 401
    assert reused.get_json()["error"]["code"] == "TOKEN_REVOKED"

    # Logout revokes both current access_2 and optional body refresh_2.
    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers=_auth_header(access_2),
        json={"refresh_token": refresh_2},
    )
    assert logout_resp.status_code == 200

    assert client.get("/api/v1/auth/me", headers=_auth_header(access_2)).status_code == 401
    assert (
        client.post("/api/v1/auth/refresh", headers=_auth_header(refresh_2)).status_code
        == 401
    )
    assert db_session.query(RevokedToken).count() >= 3


def test_forgot_and_reset_password_flow(client, db_session):
    _register(client)

    existing = client.post("/api/v1/auth/forgot-password", json={"email": "riya@forensiqx.local"})
    missing = client.post("/api/v1/auth/forgot-password", json={"email": "ghost@forensiqx.local"})
    assert existing.status_code == 200
    assert missing.status_code == 200
    assert existing.get_json()["message"] == missing.get_json()["message"]
    assert existing.get_json()["data"] is None
    assert missing.get_json()["data"] is None

    # Issue a token out-of-band to verify reset logic without leaking via API.
    user = db_session.query(User).filter_by(email="riya@forensiqx.local").first()
    raw_token = issue_password_reset_token(user)
    db_session.commit()

    # Raw token is never stored in DB.
    stored_token = (
        db_session.query(PasswordResetToken)
        .filter_by(user_id=user.id)
        .order_by(PasswordResetToken.created_at.desc())
        .first()
    )
    assert stored_token.token_hash != raw_token

    reset_ok = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": NEW_STRONG_PASS},
    )
    assert reset_ok.status_code == 200

    # Token is single-use.
    reset_reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherStrong!2026"},
    )
    assert reset_reuse.status_code == 401

    assert _login(client, password=STRONG_PASS).status_code == 401
    assert _login(client, password=NEW_STRONG_PASS).status_code == 200

    # Expired token fails.
    expired_token = issue_password_reset_token(user)
    db_session.flush()
    rec = (
        db_session.query(PasswordResetToken)
        .filter_by(user_id=user.id, used_at=None)
        .first()
    )
    rec.expires_at = utc_now() - timedelta(minutes=1)
    db_session.commit()
    expired_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": expired_token, "new_password": "YetAnother!2026"},
    )
    assert expired_resp.status_code == 401


def test_mfa_setup_verify_login_replay_protection_and_disable(client, db_session):
    _register(client)
    access_token = _login(client).get_json()["data"]["access_token"]

    setup_resp = client.post("/api/v1/auth/mfa/setup", headers=_auth_header(access_token))
    assert setup_resp.status_code == 200
    setup_data = setup_resp.get_json()["data"]
    assert setup_data["mfa_enabled"] is False
    assert setup_data["otpauth_uri"].startswith("otpauth://totp/FORENSIQx:")
    secret = setup_data["secret"]

    # Secret must be encrypted at rest in DB (never stored in plaintext).
    cred = db_session.query(MFACredential).first()
    assert cred.is_enabled is False
    assert secret not in cred.encrypted_secret

    # Bad code must not enable MFA.
    bad_verify = client.post(
        "/api/v1/auth/mfa/verify-setup",
        headers=_auth_header(access_token),
        json={"code": "000000"},
    )
    assert bad_verify.status_code == 401
    db_session.refresh(cred)
    assert cred.is_enabled is False

    # Valid code enables MFA and returns 8 plaintext recovery codes stored hashed.
    totp = pyotp.TOTP(secret)
    good_code = totp.now()
    good_verify = client.post(
        "/api/v1/auth/mfa/verify-setup",
        headers=_auth_header(access_token),
        json={"code": good_code},
    )
    assert good_verify.status_code == 200
    verify_data = good_verify.get_json()["data"]
    assert verify_data["mfa_enabled"] is True
    recovery_codes = verify_data["recovery_codes"]
    assert len(recovery_codes) == 8

    db_codes = db_session.query(MFARecoveryCode).all()
    assert len(db_codes) == 8
    raw_first = recovery_codes[0].replace("-", "")
    assert all(raw_first not in c.code_hash for c in db_codes)

    # Next login requires MFA and issues a challenge token (NOT an access token).
    login_mfa = _login(client)
    assert login_mfa.status_code == 200
    challenge_token = login_mfa.get_json()["data"]["mfa_challenge_token"]
    assert login_mfa.get_json()["data"]["mfa_required"] is True

    # Challenge token must NOT grant access to normal protected endpoints.
    blocked_me = client.get("/api/v1/auth/me", headers=_auth_header(challenge_token))
    assert blocked_me.status_code == 401
    assert blocked_me.get_json()["error"]["code"] == "INVALID_TOKEN_PURPOSE"

    # Replaying the exact same TOTP code used during setup must be rejected.
    replay = client.post(
        "/api/v1/auth/mfa/verify-login",
        headers=_auth_header(challenge_token),
        json={"code": good_code},
    )
    assert replay.status_code == 401

    # Use a one-time recovery code to complete login.
    rec_ok = client.post(
        "/api/v1/auth/mfa/verify-login",
        headers=_auth_header(challenge_token),
        json={"recovery_code": recovery_codes[0]},
    )
    assert rec_ok.status_code == 200
    new_access = rec_ok.get_json()["data"]["access_token"]
    assert new_access

    # Challenge token is revoked after successful use.
    challenge_reuse = client.post(
        "/api/v1/auth/mfa/verify-login",
        headers=_auth_header(challenge_token),
        json={"recovery_code": recovery_codes[1]},
    )
    assert challenge_reuse.status_code == 401

    # Reusing the consumed recovery code on a new login must fail.
    ch2 = _login(client).get_json()["data"]["mfa_challenge_token"]
    rec_reuse = client.post(
        "/api/v1/auth/mfa/verify-login",
        headers=_auth_header(ch2),
        json={"recovery_code": recovery_codes[0]},
    )
    assert rec_reuse.status_code == 401

    # Disable MFA using password + second unused recovery code.
    disable_resp = client.post(
        "/api/v1/auth/mfa/disable",
        headers=_auth_header(new_access),
        json={"password": STRONG_PASS, "recovery_code": recovery_codes[1]},
    )
    assert disable_resp.status_code == 200
    assert disable_resp.get_json()["data"]["mfa_enabled"] is False
    assert _login(client).get_json()["data"]["mfa_required"] is False


def test_mfa_lockout_after_repeated_failures(client, db_session):
    _register(client)
    access_token = _login(client).get_json()["data"]["access_token"]
    _enable_mfa_for_logged_in_user(client, access_token)

    challenge = _login(client).get_json()["data"]["mfa_challenge_token"]
    for _ in range(MFA_MAX_FAILED_ATTEMPTS):
        resp = client.post(
            "/api/v1/auth/mfa/verify-login",
            headers=_auth_header(challenge),
            json={"code": "999999"},
        )
        assert resp.status_code == 401

    locked_resp = client.post(
        "/api/v1/auth/mfa/verify-login",
        headers=_auth_header(challenge),
        json={"code": "999999"},
    )
    assert locked_resp.status_code == 403
    assert locked_resp.get_json()["error"]["code"] == "MFA_LOCKED"


def test_rbac_role_update_and_unauthorized_case_access(client, db_session):
    admin = _create_user_with_role(
        db_session, name="Admin", email="admin@forensiqx.local", role="admin"
    )
    owner = _create_user_with_role(
        db_session, name="Owner", email="owner@forensiqx.local", role="lead_investigator"
    )
    assigned = _create_user_with_role(
        db_session, name="Assigned", email="assigned@forensiqx.local", role="investigator"
    )
    outsider = _create_user_with_role(
        db_session, name="Outsider", email="outsider@forensiqx.local", role="viewer"
    )

    case_a = InvestigationCase(
        case_number="CASE-RBAC-001",
        title="Sensitive Breach",
        created_by_id=owner.id,
        assigned_investigator_id=assigned.id,
    )
    case_b = InvestigationCase(
        case_number="CASE-RBAC-002",
        title="Unrelated Case",
        created_by_id=admin.id,
    )
    db_session.add_all([case_a, case_b])
    db_session.commit()

    admin_tok = _login(client, email="admin@forensiqx.local").get_json()["data"]["access_token"]
    owner_tok = _login(client, email="owner@forensiqx.local").get_json()["data"]["access_token"]
    assigned_tok = _login(client, email="assigned@forensiqx.local").get_json()["data"]["access_token"]
    outsider_tok = _login(client, email="outsider@forensiqx.local").get_json()["data"]["access_token"]

    # Non-admin cannot promote roles.
    deny_role = client.patch(
        f"/api/v1/auth/users/{outsider.id}/role",
        headers=_auth_header(owner_tok),
        json={"role": "admin"},
    )
    assert deny_role.status_code == 403
    assert deny_role.get_json()["error"]["code"] == "INSUFFICIENT_ROLE"

    # Admin can promote outsider to investigator.
    ok_role = client.patch(
        f"/api/v1/auth/users/{outsider.id}/role",
        headers=_auth_header(admin_tok),
        json={"role": "investigator"},
    )
    assert ok_role.status_code == 200
    assert ok_role.get_json()["data"]["user"]["role"] == "investigator"

    # Case listing scopes strictly by ownership/assignment unless admin.
    admin_list = client.get("/api/v1/cases", headers=_auth_header(admin_tok)).get_json()["data"]["cases"]
    owner_list = client.get("/api/v1/cases", headers=_auth_header(owner_tok)).get_json()["data"]["cases"]
    outsider_list = client.get("/api/v1/cases", headers=_auth_header(outsider_tok)).get_json()["data"]["cases"]
    assert len(admin_list) == 2
    assert [c["case_number"] for c in owner_list] == ["CASE-RBAC-001"]
    assert outsider_list == []

    # Assigned investigator can access case_a; outsider gets 403 + audit entry.
    assert client.get(f"/api/v1/cases/{case_a.id}", headers=_auth_header(assigned_tok)).status_code == 200
    denied_case = client.get(f"/api/v1/cases/{case_a.id}", headers=_auth_header(outsider_tok))
    assert denied_case.status_code == 403
    assert denied_case.get_json()["error"]["code"] == "CASE_ACCESS_DENIED"

    assert (
        db_session.query(AuditLog).filter_by(action="ACCESS_DENIED_ROLE").count() == 1
    )
    assert (
        db_session.query(AuditLog).filter_by(action="CASE_ACCESS_DENIED").count() == 1
    )


def test_login_rate_limiting_returns_429(tmp_path):
    limited_app = create_app(
        "testing",
        overrides={
            "RATELIMIT_ENABLED": True,
            "EVIDENCE_STORAGE_ROOT": tmp_path / "storage",
            "EVIDENCE_ORIGINALS_DIR": tmp_path / "storage" / "originals",
            "EVIDENCE_WORKING_DIR": tmp_path / "storage" / "working",
            "EVIDENCE_REDACTED_DIR": tmp_path / "storage" / "redacted",
        },
    )
    with limited_app.app_context():
        db.create_all()
        limiter.reset()
        test_client = limited_app.test_client()
        try:
            statuses = [
                test_client.post(
                    "/api/v1/auth/login",
                    json={"email": "rate@forensiqx.local", "password": "WrongPassword!1"},
                ).status_code
                for _ in range(6)
            ]
            assert statuses[:5] == [401, 401, 401, 401, 401]
            assert statuses[5] == 429
        finally:
            limiter.reset()
            db.session.remove()
            db.drop_all()
            db.engine.dispose()


def test_audit_logs_never_contain_plaintext_secrets(client, db_session):
    _register(client)
    tokens = _login(client).get_json()["data"]
    secret, recovery_codes = _enable_mfa_for_logged_in_user(client, tokens["access_token"])

    logs = db_session.query(AuditLog).all()
    assert len(logs) >= 4
    serialized = " ".join(str(log.details) for log in logs)
    assert STRONG_PASS not in serialized
    assert secret not in serialized
    assert recovery_codes[0] not in serialized
    assert tokens["access_token"] not in serialized
