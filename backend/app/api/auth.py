"""Authentication, MFA (TOTP + recovery codes), token lifecycle, and role management APIs."""

from __future__ import annotations

import re
import uuid

from flask import Blueprint, request
from flask_jwt_extended import (
    decode_token,
    get_jwt,
    verify_jwt_in_request,
)
from marshmallow import RAISE, Schema, ValidationError as MarshmallowValidationError, fields, validates

from app.errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.extensions import db, limiter
from app.models.auth import MFACredential
from app.models.base import utc_now
from app.models.user import USER_ROLES, User
from app.services.audit_service import record_audit_event
from app.services.auth_service import (
    build_totp_uri,
    consume_password_reset_token,
    decrypt_mfa_secret,
    encrypt_mfa_secret,
    generate_recovery_codes,
    generate_totp_secret,
    is_mfa_locked,
    issue_auth_tokens,
    issue_mfa_challenge_token,
    issue_password_reset_token,
    record_mfa_failure,
    replace_recovery_codes,
    reset_mfa_failures,
    revoke_token_jti,
    verify_and_consume_recovery_code,
    verify_totp_code,
)
from app.services.rbac import get_authenticated_user, require_auth, require_roles
from app.utils.responses import success_response

auth_bp = Blueprint("auth", __name__)

PASSWORD_UPPER_RE = re.compile(r"[A-Z]")
PASSWORD_LOWER_RE = re.compile(r"[a-z]")
PASSWORD_DIGIT_RE = re.compile(r"\d")
PASSWORD_SYMBOL_RE = re.compile(r"[^A-Za-z0-9\s]")

GENERIC_RESET_MESSAGE = (
    "If an active account matches that email address, password reset instructions have been prepared."
)


def _validate_strong_password(value: str) -> None:
    if len(value) < 8 or len(value) > 128:
        raise MarshmallowValidationError("Password must be between 8 and 128 characters.")
    if not (
        PASSWORD_UPPER_RE.search(value)
        and PASSWORD_LOWER_RE.search(value)
        and PASSWORD_DIGIT_RE.search(value)
        and PASSWORD_SYMBOL_RE.search(value)
    ):
        raise MarshmallowValidationError(
            "Password must include uppercase, lowercase, numeric, and special characters."
        )


def _load_json(schema: Schema) -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    try:
        return schema.load(payload)
    except MarshmallowValidationError as exc:
        raise ValidationError("Invalid request payload.", details=exc.messages) from exc


class RegisterSchema(Schema):
    class Meta:
        unknown = RAISE  # Explicitly rejects client-supplied role/account_status/is_admin.

    name = fields.String(required=True)
    email = fields.Email(required=True)
    password = fields.String(required=True, load_only=True)

    @validates("name")
    def validate_name(self, value: str, **_kwargs) -> None:
        cleaned = value.strip()
        if len(cleaned) < 2 or len(cleaned) > 120:
            raise MarshmallowValidationError("Name must be between 2 and 120 characters.")

    @validates("password")
    def validate_password(self, value: str, **_kwargs) -> None:
        _validate_strong_password(value)


class LoginSchema(Schema):
    class Meta:
        unknown = RAISE

    email = fields.Email(required=True)
    password = fields.String(required=True, load_only=True)


class ForgotPasswordSchema(Schema):
    class Meta:
        unknown = RAISE

    email = fields.Email(required=True)


class ResetPasswordSchema(Schema):
    class Meta:
        unknown = RAISE

    token = fields.String(required=True, load_only=True)
    new_password = fields.String(required=True, load_only=True)

    @validates("new_password")
    def validate_new_password(self, value: str, **_kwargs) -> None:
        _validate_strong_password(value)


class TOTPCodeSchema(Schema):
    class Meta:
        unknown = RAISE

    code = fields.String(required=True, load_only=True)


class MFALoginVerifySchema(Schema):
    class Meta:
        unknown = RAISE

    code = fields.String(required=False, load_only=True, allow_none=True)
    recovery_code = fields.String(required=False, load_only=True, allow_none=True)


class MFADisableSchema(Schema):
    class Meta:
        unknown = RAISE

    password = fields.String(required=True, load_only=True)
    code = fields.String(required=False, load_only=True, allow_none=True)
    recovery_code = fields.String(required=False, load_only=True, allow_none=True)


class RoleUpdateSchema(Schema):
    class Meta:
        unknown = RAISE

    role = fields.String(required=True)

    @validates("role")
    def validate_role(self, value: str, **_kwargs) -> None:
        if value.strip().lower() not in USER_ROLES:
            raise MarshmallowValidationError(
                f"Invalid role. Expected one of: {', '.join(sorted(USER_ROLES))}."
            )


def _serialize_user_with_mfa(user: User) -> dict[str, object]:
    data = user.to_dict()
    cred = db.session.query(MFACredential).filter_by(user_id=user.id).first()
    data["mfa_enabled"] = bool(cred and cred.is_enabled)
    return data


@auth_bp.post("/auth/register")
@limiter.limit("10 per minute")
def register():
    """Register a new account with least-privilege default role ('viewer')."""
    data = _load_json(RegisterSchema())
    email = data["email"].strip().lower()

    if db.session.query(User.id).filter_by(email=email).first() is not None:
        record_audit_event(
            "USER_REGISTER_CONFLICT",
            "user",
            details={"email_domain": email.split("@")[-1]},
        )
        db.session.commit()
        raise ConflictError("An account with this email already exists.")

    user = User(
        name=data["name"].strip(),
        email=email,
        role="viewer",  # Never allow self-assignment of elevated roles.
        account_status="active",
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.flush()

    record_audit_event(
        "USER_REGISTERED",
        "user",
        user_id=user.id,
        entity_id=user.id,
        details={"role": user.role},
    )
    db.session.commit()

    return success_response(
        data={"user": _serialize_user_with_mfa(user)},
        message="Account registered successfully.",
        status_code=201,
    )


@auth_bp.post("/auth/login")
@limiter.limit("5 per minute")
def login():
    """Authenticate user credentials and issue JWTs or an MFA challenge token."""
    data = _load_json(LoginSchema())
    email = data["email"].strip().lower()
    password = data["password"]

    user = db.session.query(User).filter_by(email=email).first()
    if not user or not user.check_password(password):
        record_audit_event(
            "LOGIN_FAILED",
            "auth",
            user_id=user.id if user else None,
            entity_id=user.id if user else None,
            details={"reason": "invalid_credentials"},
        )
        db.session.commit()
        raise AuthenticationError(
            "Invalid email or password.",
            error_code="INVALID_CREDENTIALS",
        )

    if user.account_status != "active":
        record_audit_event(
            "LOGIN_BLOCKED_ACCOUNT_STATUS",
            "auth",
            user_id=user.id,
            entity_id=user.id,
            details={"account_status": user.account_status},
        )
        db.session.commit()
        raise AuthorizationError(
            "Account is not active.",
            error_code="ACCOUNT_INACTIVE",
        )

    cred = db.session.query(MFACredential).filter_by(user_id=user.id).first()
    if cred and cred.is_enabled:
        challenge_token = issue_mfa_challenge_token(user)
        record_audit_event(
            "LOGIN_MFA_REQUIRED",
            "auth",
            user_id=user.id,
            entity_id=user.id,
        )
        db.session.commit()
        return success_response(
            data={
                "mfa_required": True,
                "mfa_challenge_token": challenge_token,
                "token_type": "Bearer",
            },
            message="Multi-factor authentication verification required.",
            status_code=200,
        )

    user.last_login_at = utc_now()
    tokens = issue_auth_tokens(user)
    record_audit_event(
        "LOGIN_SUCCESS",
        "auth",
        user_id=user.id,
        entity_id=user.id,
        details={"mfa_used": False},
    )
    db.session.commit()

    return success_response(
        data={
            "mfa_required": False,
            **tokens,
            "user": _serialize_user_with_mfa(user),
        },
        message="Login successful.",
    )


@auth_bp.post("/auth/mfa/verify-login")
@limiter.limit("5 per minute")
def mfa_verify_login():
    """Complete MFA challenge using a TOTP authenticator code or recovery code."""
    verify_jwt_in_request()
    claims = get_jwt()
    user = get_authenticated_user(required_purpose="mfa_challenge")

    cred = db.session.query(MFACredential).filter_by(user_id=user.id).first()
    if not cred or not cred.is_enabled:
        raise AuthenticationError("MFA is not enabled for this account.")

    if is_mfa_locked(cred):
        record_audit_event(
            "MFA_LOGIN_BLOCKED_LOCKED",
            "auth",
            user_id=user.id,
            entity_id=user.id,
        )
        db.session.commit()
        raise AuthorizationError(
            "MFA verification is temporarily locked due to repeated failed attempts.",
            error_code="MFA_LOCKED",
        )

    data = _load_json(MFALoginVerifySchema())
    totp_code = data.get("code")
    recovery_code = data.get("recovery_code")

    if bool(totp_code) == bool(recovery_code):
        raise ValidationError("Provide exactly one of 'code' or 'recovery_code'.")

    verified = False
    method = "totp"
    if totp_code:
        plain_secret = decrypt_mfa_secret(cred.encrypted_secret)
        verified, matched_step = verify_totp_code(
            plain_secret,
            totp_code,
            last_used_step=cred.last_used_step,
        )
        if verified:
            cred.last_used_step = matched_step
    else:
        method = "recovery_code"
        verified = verify_and_consume_recovery_code(user.id, recovery_code or "")

    if not verified:
        record_mfa_failure(cred)
        record_audit_event(
            "MFA_LOGIN_FAILED",
            "auth",
            user_id=user.id,
            entity_id=user.id,
            details={"method": method},
        )
        db.session.commit()
        raise AuthenticationError(
            "Invalid verification code.",
            error_code="INVALID_MFA_CODE",
        )

    reset_mfa_failures(cred)
    # Revoke the single-use MFA challenge token immediately.
    revoke_token_jti(
        claims["jti"],
        "mfa_challenge",
        claims["exp"],
        user_id=user.id,
        reason="mfa_verified",
    )
    user.last_login_at = utc_now()
    tokens = issue_auth_tokens(user)

    record_audit_event(
        "LOGIN_SUCCESS",
        "auth",
        user_id=user.id,
        entity_id=user.id,
        details={"mfa_used": True, "method": method},
    )
    db.session.commit()

    return success_response(
        data={
            **tokens,
            "user": _serialize_user_with_mfa(user),
        },
        message="MFA verification successful.",
    )


@auth_bp.post("/auth/logout")
def logout():
    """Revoke the current access/refresh token (and optional body refresh_token)."""
    verify_jwt_in_request()
    claims = get_jwt()
    user = get_authenticated_user(required_purpose=claims.get("purpose", "access"))

    revoke_token_jti(
        claims["jti"],
        claims.get("type", "access"),
        claims["exp"],
        user_id=user.id,
        reason="logout",
    )

    body = request.get_json(silent=True) or {}
    optional_refresh = body.get("refresh_token") if isinstance(body, dict) else None
    if isinstance(optional_refresh, str) and optional_refresh.strip():
        try:
            decoded = decode_token(optional_refresh.strip())
            if (
                decoded.get("type") == "refresh"
                and str(decoded.get("sub")) == str(user.id)
                and decoded.get("jti")
            ):
                revoke_token_jti(
                    decoded["jti"],
                    "refresh",
                    decoded["exp"],
                    user_id=user.id,
                    reason="logout",
                )
        except Exception:
            # Ignore invalid optional refresh token; primary token is still revoked.
            pass

    record_audit_event(
        "LOGOUT",
        "auth",
        user_id=user.id,
        entity_id=user.id,
    )
    db.session.commit()

    return success_response(data=None, message="Logged out successfully.")


@auth_bp.get("/auth/me")
@require_auth
def me():
    """Return the currently authenticated user profile and MFA status."""
    user = get_authenticated_user(required_purpose="access")
    return success_response(
        data={"user": _serialize_user_with_mfa(user)},
        message="Authenticated user retrieved.",
    )


@auth_bp.post("/auth/refresh")
def refresh():
    """Rotate a valid refresh token and issue a fresh access + refresh token pair."""
    verify_jwt_in_request(refresh=True)
    claims = get_jwt()
    user = get_authenticated_user(required_purpose="refresh")

    # Single-use refresh rotation: revoke the presented refresh token.
    revoke_token_jti(
        claims["jti"],
        "refresh",
        claims["exp"],
        user_id=user.id,
        reason="refresh_rotation",
    )
    tokens = issue_auth_tokens(user)

    record_audit_event(
        "TOKEN_REFRESHED",
        "auth",
        user_id=user.id,
        entity_id=user.id,
    )
    db.session.commit()

    return success_response(
        data=tokens,
        message="Tokens refreshed successfully.",
    )


@auth_bp.post("/auth/forgot-password")
@limiter.limit("5 per minute")
def forgot_password():
    """Prepare a hashed reset token without revealing whether the email exists."""
    data = _load_json(ForgotPasswordSchema())
    email = data["email"].strip().lower()

    user = db.session.query(User).filter_by(email=email).first()
    if user and user.account_status == "active":
        # Raw token is intentionally NOT returned or logged; integrate email/SMS
        # transport in deployment when mail delivery is configured.
        _raw_token = issue_password_reset_token(user)
        record_audit_event(
            "PASSWORD_RESET_REQUESTED",
            "auth",
            user_id=user.id,
            entity_id=user.id,
            details={"delivery": "pending_mail_transport"},
        )
        db.session.commit()
    else:
        record_audit_event(
            "PASSWORD_RESET_REQUESTED_UNMATCHED",
            "auth",
            details={"email_domain": email.split("@")[-1]},
        )
        db.session.commit()

    return success_response(data=None, message=GENERIC_RESET_MESSAGE)


@auth_bp.post("/auth/reset-password")
@limiter.limit("5 per minute")
def reset_password():
    """Reset password using a valid, unused, unexpired reset token."""
    data = _load_json(ResetPasswordSchema())
    user = consume_password_reset_token(data["token"], data["new_password"])
    if not user:
        record_audit_event(
            "PASSWORD_RESET_FAILED",
            "auth",
            details={"reason": "invalid_or_expired_token"},
        )
        db.session.commit()
        raise AuthenticationError(
            "Invalid or expired password reset token.",
            error_code="INVALID_RESET_TOKEN",
        )

    record_audit_event(
        "PASSWORD_RESET_COMPLETED",
        "auth",
        user_id=user.id,
        entity_id=user.id,
    )
    db.session.commit()

    return success_response(
        data=None,
        message="Password has been reset successfully. Please log in with your new password.",
    )


@auth_bp.post("/auth/mfa/setup")
@require_auth
def mfa_setup():
    """Initiate TOTP MFA setup. MFA remains disabled until verified."""
    user = get_authenticated_user(required_purpose="access")
    cred = db.session.query(MFACredential).filter_by(user_id=user.id).first()
    if cred and cred.is_enabled:
        raise ConflictError("MFA is already enabled for this account.")

    plain_secret = generate_totp_secret()
    encrypted = encrypt_mfa_secret(plain_secret)
    if cred:
        cred.encrypted_secret = encrypted
        cred.is_enabled = False
        cred.verified_at = None
        cred.last_used_step = None
        reset_mfa_failures(cred)
    else:
        cred = MFACredential(
            user_id=user.id,
            encrypted_secret=encrypted,
            is_enabled=False,
        )
        db.session.add(cred)

    record_audit_event(
        "MFA_SETUP_INITIATED",
        "mfa_credential",
        user_id=user.id,
        entity_id=user.id,
    )
    db.session.commit()

    return success_response(
        data={
            "mfa_enabled": False,
            "secret": plain_secret,
            "otpauth_uri": build_totp_uri(plain_secret, user.email),
            "digits": 6,
            "interval_seconds": 30,
        },
        message="MFA setup initiated. Verify a code to enable MFA.",
    )


@auth_bp.post("/auth/mfa/verify-setup")
@require_auth
@limiter.limit("10 per minute")
def mfa_verify_setup():
    """Verify an authenticator TOTP code to activate MFA and issue one-time recovery codes."""
    user = get_authenticated_user(required_purpose="access")
    cred = db.session.query(MFACredential).filter_by(user_id=user.id).first()
    if not cred:
        raise NotFoundError("MFA setup has not been initiated for this account.")
    if cred.is_enabled:
        raise ConflictError("MFA is already enabled for this account.")

    data = _load_json(TOTPCodeSchema())
    plain_secret = decrypt_mfa_secret(cred.encrypted_secret)
    valid, matched_step = verify_totp_code(plain_secret, data["code"])
    if not valid:
        record_audit_event(
            "MFA_SETUP_VERIFICATION_FAILED",
            "mfa_credential",
            user_id=user.id,
            entity_id=user.id,
        )
        db.session.commit()
        raise AuthenticationError(
            "Invalid authenticator code. MFA remains disabled.",
            error_code="INVALID_MFA_CODE",
        )

    plaintext_codes, hashed_codes = generate_recovery_codes()
    replace_recovery_codes(user.id, hashed_codes)
    cred.is_enabled = True
    cred.verified_at = utc_now()
    cred.last_used_step = matched_step
    reset_mfa_failures(cred)

    record_audit_event(
        "MFA_ENABLED",
        "mfa_credential",
        user_id=user.id,
        entity_id=user.id,
        details={"recovery_codes_issued": len(hashed_codes)},
    )
    db.session.commit()

    return success_response(
        data={
            "mfa_enabled": True,
            "recovery_codes": plaintext_codes,
        },
        message="MFA enabled. Store these recovery codes securely; they will not be shown again.",
    )


@auth_bp.post("/auth/mfa/disable")
@require_auth
def mfa_disable():
    """Disable MFA after verifying current password and a valid TOTP or recovery code."""
    user = get_authenticated_user(required_purpose="access")
    cred = db.session.query(MFACredential).filter_by(user_id=user.id).first()
    if not cred or not cred.is_enabled:
        raise ConflictError("MFA is not currently enabled.")

    data = _load_json(MFADisableSchema())
    if not user.check_password(data["password"]):
        raise AuthenticationError("Invalid password.", error_code="INVALID_CREDENTIALS")

    totp_code = data.get("code")
    recovery_code = data.get("recovery_code")
    if bool(totp_code) == bool(recovery_code):
        raise ValidationError("Provide exactly one of 'code' or 'recovery_code'.")

    if totp_code:
        plain_secret = decrypt_mfa_secret(cred.encrypted_secret)
        verified, _step = verify_totp_code(
            plain_secret, totp_code, last_used_step=cred.last_used_step
        )
    else:
        verified = verify_and_consume_recovery_code(user.id, recovery_code or "")

    if not verified:
        raise AuthenticationError(
            "Invalid verification code.",
            error_code="INVALID_MFA_CODE",
        )

    cred.is_enabled = False
    cred.verified_at = None
    cred.last_used_step = None
    reset_mfa_failures(cred)
    replace_recovery_codes(user.id, [])

    record_audit_event(
        "MFA_DISABLED",
        "mfa_credential",
        user_id=user.id,
        entity_id=user.id,
    )
    db.session.commit()

    return success_response(data={"mfa_enabled": False}, message="MFA has been disabled.")


@auth_bp.patch("/auth/users/<uuid:user_id>/role")
@require_roles("admin")
def update_user_role(user_id: uuid.UUID):
    """Admin-only endpoint to update a user's RBAC role."""
    actor = get_authenticated_user(required_purpose="access")
    target = db.session.get(User, user_id)
    if not target:
        raise NotFoundError("User not found.")

    data = _load_json(RoleUpdateSchema())
    new_role = data["role"].strip().lower()
    old_role = target.role
    target.role = new_role

    record_audit_event(
        "USER_ROLE_UPDATED",
        "user",
        user_id=actor.id,
        entity_id=target.id,
        details={"old_role": old_role, "new_role": new_role},
    )
    db.session.commit()

    return success_response(
        data={"user": _serialize_user_with_mfa(target)},
        message="User role updated successfully.",
    )
