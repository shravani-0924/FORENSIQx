"""Read-only RBAC-enforced case access endpoints (Phase 4 authorization enforcement).

Full case management CRUD and evidence ingestion are implemented in later phases.
"""

from __future__ import annotations

import uuid

from flask import Blueprint
from sqlalchemy import or_

from app.models.case import InvestigationCase
from app.services.rbac import authorize_case_access, get_authenticated_user, require_auth
from app.utils.responses import success_response

cases_bp = Blueprint("cases", __name__)


@cases_bp.get("/cases")
@require_auth
def list_authorized_cases():
    """Return only the investigation cases the authenticated user may access."""
    user = get_authenticated_user(required_purpose="access")
    query = InvestigationCase.query
    if user.role != "admin":
        query = query.filter(
            or_(
                InvestigationCase.created_by_id == user.id,
                InvestigationCase.assigned_investigator_id == user.id,
            )
        )
    cases = query.order_by(InvestigationCase.created_at.desc()).all()
    return success_response(
        data={"cases": [case.to_dict() for case in cases]},
        message="Authorized cases retrieved.",
    )


@cases_bp.get("/cases/<uuid:case_id>")
@require_auth
def get_case(case_id: uuid.UUID):
    """Retrieve a single case only if the caller is authorized to access it."""
    user = get_authenticated_user(required_purpose="access")
    case = authorize_case_access(user, case_id, require_write=False)
    return success_response(
        data={"case": case.to_dict()},
        message="Case retrieved.",
    )
