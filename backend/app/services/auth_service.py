"""Authentication, MFA (TOTP + recovery codes), token revocation, and password reset helpers."""

from __future__ import annotations

import base64
import hashlib
import os
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from flask import current_app
from flask_jwt_extended import create_access_token, create_refresh_token
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.auth import MFACredential, MFARecoveryCode, PasswordResetToken, RevokedToken
from app.models.base import utc_now
from app.models.user import User

TOTP_ISSUER_NAME = "FORENSIQx"
TOTP_DIGITS = 6
TOTP_INTERVAL_SECONDS = 30
TOTP_VALID_WINDOW = 1

RECOVERY_CODE_COUNT = 8
RECOVERY_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # excludes ambiguous 0/O/1/I

MFA_MAX_FAILED_ATTEMPTS = 5
MFA_LOCKOUT_MINUTES = 15
MFA_CHALLENGE_EXPIRES_MINUTES = 5
PASSWORD_RESET_EXPIRES_MINUTES = 60


def _get_mfa_cipher() -> Fernet:
    """Return a Fernet cipher for encrypting TOTP secrets at rest.

    Uses MFA_ENCRYPTION_KEY if explicitly configured; otherwise derives a
    domain-separated 32-byte key from SECRET_KEY via SHA-256.
    """
    explicit_key = os.getenv("MFA_ENCRYPTION_KEY", "").strip()
    if explicit_key:
        return Fernet(explicit_key.encode("utf-8"))

    secret_key = str(current_app.config.get("SECRET_KEY", "")).encode("utf-8")
    if not secret_key:
        raise RuntimeError("SECRET_KEY or MFA_ENCRYPTION_KEY is required for MFA encryption.")
    derived = hashlib.sha256(b"forensiqx:mfa-totp-secret:v1:" + secret_key).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def generate_totp_secret() -> str:
    """Generate a cryptographically random Base32 TOTP secret."""
    return pyotp.random_base32(length=32)


def encrypt_mfa_secret(plain_secret: str) -> str:
    return _get_mfa_cipher().encrypt(plain_secret.encode("utf-8")).decode("utf-8")


def decrypt_mfa_secret(encrypted_secret: str) -> str:
    try:
        return _get_mfa_cipher().decrypt(encrypted_secret.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("Unable to decrypt MFA secret with the configured key.") from exc


def build_totp_uri(plain_secret: str, email: str) -> str:
    totp = pyotp.TOTP(
        plain_secret,
        digits=TOTP_DIGITS,
        interval=TOTP_INTERVAL_SECONDS,
    )
    return totp.provisioning_uri(name=email, issuer_name=TOTP_ISSUER_NAME)


def verify_totp_code(
    plain_secret: str,
    candidate_code: str,
    *,
    last_used_step: int | None = None,
    now_timestamp: float | None = None,
) -> tuple[bool, int | None]:
    """Verify a 6-digit TOTP code while rejecting replay of already-used steps."""
    code = (candidate_code or "").strip().replace(" ", "")
    if len(code) != TOTP_DIGITS or not code.isdigit():
        return False, None

    totp = pyotp.TOTP(
        plain_secret,
        digits=TOTP_DIGITS,
        interval=TOTP_INTERVAL_SECONDS,
    )
    current_ts = now_timestamp if now_timestamp is not None else time.time()
    base_step = int(current_ts // TOTP_INTERVAL_SECONDS)

    for offset in range(-TOTP_VALID_WINDOW, TOTP_VALID_WINDOW + 1):
        step = base_step + offset
        expected = totp.at(step * TOTP_INTERVAL_SECONDS)
        if secrets.compare_digest(expected, code):
            if last_used_step is not None and step <= last_used_step:
                return False, None
            return True, step
    return False, None


def _normalize_recovery_code(raw_code: str) -> str:
    return (raw_code or "").strip().upper().replace("-", "").replace(" ", "")


def generate_recovery_codes(count: int = RECOVERY_CODE_COUNT) -> tuple[list[str], list[str]]:
    """Generate high-entropy one-time recovery codes and their scrypt hashes."""
    plaintext_codes: list[str] = []
    hashed_codes: list[str] = []
    for _ in range(count):
        raw = "".join(secrets.choice(RECOVERY_CODE_ALPHABET) for _ in range(12))
        formatted = f"{raw[0:4]}-{raw[4:8]}-{raw[8:12]}"
        plaintext_codes.append(formatted)
        hashed_codes.append(generate_password_hash(raw, method="scrypt"))
    return plaintext_codes, hashed_codes


def verify_and_consume_recovery_code(user_id: uuid.UUID, candidate_code: str) -> bool:
    """Verify a recovery code against unused hashes and mark it used on success."""
    normalized = _normalize_recovery_code(candidate_code)
    if len(normalized) != 12:
        return False

    unused_codes = (
        db.session.query(MFARecoveryCode)
        .filter(
            MFARecoveryCode.user_id == user_id,
            MFARecoveryCode.used_at.is_(None),
        )
        .all()
    )
    for record in unused_codes:
        if check_password_hash(record.code_hash, normalized):
            record.used_at = utc_now()
            return True
    return False


def replace_recovery_codes(user_id: uuid.UUID, hashed_codes: list[str]) -> None:
    """Remove any prior recovery codes for the user and store new hashed ones."""
    db.session.query(MFARecoveryCode).filter(
        MFARecoveryCode.user_id == user_id
    ).delete(synchronize_session=False)
    for code_hash in hashed_codes:
        db.session.add(MFARecoveryCode(user_id=user_id, code_hash=code_hash))


def is_mfa_locked(credential: MFACredential) -> bool:
    return bool(credential.locked_until and credential.locked_until > utc_now())


def record_mfa_failure(credential: MFACredential) -> None:
    credential.failed_attempts += 1
    if credential.failed_attempts >= MFA_MAX_FAILED_ATTEMPTS:
        credential.locked_until = utc_now() + timedelta(minutes=MFA_LOCKOUT_MINUTES)
        credential.failed_attempts = 0


def reset_mfa_failures(credential: MFACredential) -> None:
    credential.failed_attempts = 0
    credential.locked_until = None


def issue_auth_tokens(user: User) -> dict[str, object]:
    """Issue a standard access + refresh JWT pair with role and purpose claims."""
    identity = str(user.id)
    access_token = create_access_token(
        identity=identity,
        additional_claims={"role": user.role, "purpose": "access"},
    )
    refresh_token = create_refresh_token(
        identity=identity,
        additional_claims={"role": user.role, "purpose": "refresh"},
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "expires_in": int(current_app.config["JWT_ACCESS_TOKEN_EXPIRES"].total_seconds()),
    }


def issue_mfa_challenge_token(user: User) -> str:
    """Issue a short-lived non-access token requiring MFA completion."""
    return create_access_token(
        identity=str(user.id),
        expires_delta=timedelta(minutes=MFA_CHALLENGE_EXPIRES_MINUTES),
        additional_claims={"purpose": "mfa_challenge"},
    )


def revoke_token_jti(
    jti: str,
    token_type: str,
    exp_timestamp: int | float,
    *,
    user_id: uuid.UUID | str | None = None,
    reason: str = "logout",
) -> None:
    """Persist a revoked JWT jti in the blocklist (idempotent)."""
    existing = db.session.query(RevokedToken).filter_by(jti=jti).first()
    if existing:
        return

    parsed_uid = uuid.UUID(str(user_id)) if user_id else None
    expires_at = datetime.fromtimestamp(float(exp_timestamp), tz=timezone.utc)
    normalized_type = token_type if token_type in {"access", "refresh", "mfa_challenge"} else "access"
    db.session.add(
        RevokedToken(
            jti=jti,
            token_type=normalized_type,
            user_id=parsed_uid,
            reason=reason,
            expires_at=expires_at,
        )
    )


def is_token_revoked(jti: str) -> bool:
    """Return True if the JWT jti appears in the revoked_tokens table."""
    if not jti:
        return True
    return (
        db.session.query(RevokedToken.id).filter_by(jti=jti).first() is not None
    )


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_password_reset_token(user: User) -> str:
    """Create a single-use password reset token, storing only its SHA-256 hash.

    Returns the raw token for out-of-band delivery (never include in HTTP responses
    or logs).
    """
    # Invalidate prior unused reset tokens for this user.
    db.session.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": utc_now()}, synchronize_session=False)

    raw_token = secrets.token_urlsafe(32)
    token_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_reset_token(raw_token),
        expires_at=utc_now() + timedelta(minutes=PASSWORD_RESET_EXPIRES_MINUTES),
    )
    db.session.add(token_record)
    return raw_token


def consume_password_reset_token(raw_token: str, new_password: str) -> User | None:
    """Validate and consume a reset token, updating the user's password hash."""
    if not raw_token or not isinstance(raw_token, str):
        return None

    token_hash = hash_reset_token(raw_token.strip())
    record = (
        db.session.query(PasswordResetToken)
        .filter_by(token_hash=token_hash)
        .first()
    )
    now = utc_now()
    if not record or record.used_at is not None or record.expires_at <= now:
        return None

    user = db.session.get(User, record.user_id)
    if not user or user.account_status != "active":
        return None

    user.set_password(new_password)
    record.used_at = now
    # Invalidate any other unused reset tokens for this user.
    db.session.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.id != record.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now}, synchronize_session=False)
    return user
