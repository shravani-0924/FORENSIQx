"""Role-based access control (RBAC) and object-level case authorization."""

from __future__ import annotations

import uuid
from functools import wraps
from typing import Callable

from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request

from app.errors import AuthenticationError, AuthorizationError, NotFoundError
from app.extensions import db
from app.models.case import InvestigationCase
from app.models.user import User
from app.services.audit_service import record_audit_event

WRITE_CAPABLE_ROLES = frozenset({"admin", "lead_investigator", "investigator"})


def get_authenticated_user(*, required_purpose: str = "access") -> User:
    """Load and validate the authenticated user from the current JWT.

    Rejects MFA challenge tokens on normal endpoints and rejects non-active users.
    """
    claims = get_jwt()
    purpose = claims.get("purpose", "access")
    if purpose != required_purpose:
        raise AuthenticationError(
            "Invalid token purpose for this endpoint.",
            error_code="INVALID_TOKEN_PURPOSE",
        )

    raw_identity = get_jwt_identity()
    try:
        user_id = uuid.UUID(str(raw_identity))
    except (ValueError, TypeError) as exc:
        raise AuthenticationError("Invalid user identity in token.") from exc

    user = db.session.get(User, user_id)
    if not user:
        raise AuthenticationError("User account not found.")
    if user.account_status != "active":
        raise AuthorizationError(
            "Account is not active.",
            error_code="ACCOUNT_INACTIVE",
        )
    return user


def require_auth(fn: Callable) -> Callable:
    """Require a valid, non-revoked access JWT for an active user."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        get_authenticated_user(required_purpose="access")
        return fn(*args, **kwargs)

    return wrapper


def require_roles(*allowed_roles: str) -> Callable:
    """Require a valid access JWT whose user role is in `allowed_roles`."""
    allowed = frozenset(r.lower() for r in allowed_roles)

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_authenticated_user(required_purpose="access")
            if user.role not in allowed:
                record_audit_event(
                    "ACCESS_DENIED_ROLE",
                    "authorization",
                    user_id=user.id,
                    details={
                        "user_role": user.role,
                        "required_roles": sorted(allowed),
                        "endpoint": fn.__name__,
                    },
                )
                db.session.commit()
                raise AuthorizationError(
                    "You do not have permission to perform this action.",
                    error_code="INSUFFICIENT_ROLE",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def can_access_case(user: User, case: InvestigationCase) -> bool:
    """Return True if `user` is authorized to view `case`."""
    if user.role == "admin":
        return True
    return user.id in {case.created_by_id, case.assigned_investigator_id}


def can_modify_case(user: User, case: InvestigationCase) -> bool:
    """Return True if `user` is authorized to modify `case`."""
    if user.role == "admin":
        return True
    if user.role not in WRITE_CAPABLE_ROLES:
        return False
    return user.id in {case.created_by_id, case.assigned_investigator_id}


def authorize_case_access(
    user: User,
    case_id: uuid.UUID,
    *,
    require_write: bool = False,
) -> InvestigationCase:
    """Fetch a case and enforce object-level read/write authorization."""
    case = db.session.get(InvestigationCase, case_id)
    if not case:
        raise NotFoundError("Investigation case not found.")

    allowed = can_modify_case(user, case) if require_write else can_access_case(user, case)
    if not allowed:
        record_audit_event(
            "CASE_ACCESS_DENIED",
            "investigation_case",
            user_id=user.id,
            case_id=case.id,
            entity_id=case.id,
            details={
                "user_role": user.role,
                "require_write": require_write,
            },
        )
        db.session.commit()
        raise AuthorizationError(
            "You are not authorized to access this case.",
            error_code="CASE_ACCESS_DENIED",
        )
    return case
