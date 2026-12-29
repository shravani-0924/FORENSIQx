
"""Secure one-click case handover service."""

import hashlib
import secrets
from datetime import timedelta, timezone

from sqlalchemy import select

from app.extensions import db
from app.models import (
    CaseHandover,
    InvestigationCase,
    EvidenceRecord,
    User,
    utc_now,
)
from app.services.rbac import (
    authorize_case_access,
    WRITE_CAPABLE_ROLES,
)
from app.services.evidence_service import verify_evidence_integrity
from app.services.audit_service import record_audit_event


class HandoverError(Exception):
    """Raised when a case handover operation is invalid."""
    pass


def as_utc(value):
    """Normalize database datetimes to timezone-aware UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def initiate_handover(case_id, sender_id, receiver_id, message=None):
    """Create a secure handover and return its one-time token."""

    if str(sender_id) == str(receiver_id):
        raise HandoverError("Sender and receiver must be different.")

    sender = db.session.get(User, sender_id)
    receiver = db.session.get(User, receiver_id)

    if not sender or sender.account_status != "active":
        raise HandoverError("Sender account is not active.")

    if not receiver or receiver.account_status != "active":
        raise HandoverError("Receiver account is not active.")

    if receiver.role not in WRITE_CAPABLE_ROLES:
        raise HandoverError(
            "Receiver is not authorized to investigate cases."
        )

    case = authorize_case_access(sender, case_id, require_write=True)

    token, token_hash = CaseHandover.generate_token()

    handover = CaseHandover(
        case_id=case.id,
        sender_id=sender.id,
        receiver_id=receiver.id,
        token_hash=token_hash,
        status="pending",
        expires_at=utc_now() + timedelta(hours=24),
        message=message,
    )

    try:
        db.session.add(handover)

        record_audit_event(
            "CASE_HANDOVER_INITIATED",
            "case_handover",
            user_id=sender.id,
            case_id=case.id,
            entity_id=handover.id,
            details={"receiver_id": str(receiver.id)},
        )

        db.session.commit()
        return handover, token

    except Exception:
        db.session.rollback()
        raise


def accept_handover(handover_id, receiver_id, token):
    """Accept a handover after validating token and evidence integrity."""

    try:
        handover = db.session.execute(
            select(CaseHandover)
            .where(CaseHandover.id == handover_id)
            .with_for_update()
        ).scalar_one_or_none()

        if not handover:
            raise HandoverError("Handover not found.")

        if str(handover.receiver_id) != str(receiver_id):
            raise HandoverError(
                "Not authorized to accept this handover."
            )

        if handover.status != "pending":
            raise HandoverError("Handover is no longer pending.")

        if utc_now() >= as_utc(handover.expires_at):
            handover.status = "expired"
            db.session.commit()
            raise HandoverError("Handover has expired.")

        if not isinstance(token, str) or not token:
            raise HandoverError("Invalid handover token.")

        supplied_hash = hashlib.sha256(token.encode()).hexdigest()

        if not secrets.compare_digest(
            supplied_hash, handover.token_hash
        ):
            raise HandoverError("Invalid handover token.")

        receiver = db.session.get(User, receiver_id)

        if not receiver or receiver.account_status != "active":
            raise HandoverError("Receiver account is not active.")

        if receiver.role not in WRITE_CAPABLE_ROLES:
            raise HandoverError("Receiver is not authorized.")

        case = db.session.get(InvestigationCase, handover.case_id)

        if not case:
            raise HandoverError("Case not found.")

        evidence_records = db.session.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.case_id == handover.case_id
            )
        ).scalars().all()

        for evidence in evidence_records:
            status, current_hash, explanation = (
                verify_evidence_integrity(evidence)
            )

            if status != "MATCH":
                raise HandoverError(
                    f"Evidence integrity verification failed: {status}."
                )

        case.assigned_investigator_id = receiver.id
        handover.status = "accepted"
        handover.accepted_at = utc_now()

        # Consume the token after successful acceptance.
        handover.token_hash = hashlib.sha256(
            secrets.token_bytes(32)
        ).hexdigest()

        record_audit_event(
            "CASE_HANDOVER_ACCEPTED",
            "case_handover",
            user_id=receiver.id,
            case_id=case.id,
            entity_id=handover.id,
            details={
                "sender_id": str(handover.sender_id),
                "evidence_count": len(evidence_records),
                "integrity_verified": True,
            },
        )

        db.session.commit()
        return handover

    except HandoverError:
        db.session.rollback()
        raise

    except Exception:
        db.session.rollback()
        raise


def reject_handover(handover_id, receiver_id):
    """Allow only the intended receiver to reject a pending handover."""

    handover = db.session.get(CaseHandover, handover_id)

    if not handover or str(handover.receiver_id) != str(receiver_id):
        raise HandoverError("Handover not found or unauthorized.")

    if handover.status != "pending":
        raise HandoverError("Handover is no longer pending.")

    try:
        handover.status = "rejected"

        record_audit_event(
            "CASE_HANDOVER_REJECTED",
            "case_handover",
            user_id=receiver_id,
            case_id=handover.case_id,
            entity_id=handover.id,
        )

        db.session.commit()
        return handover

    except Exception:
        db.session.rollback()
        raise


def cancel_handover(handover_id, sender_id):
    """Allow only the sender to cancel a pending handover."""

    handover = db.session.get(CaseHandover, handover_id)

    if not handover or str(handover.sender_id) != str(sender_id):
        raise HandoverError("Handover not found or unauthorized.")

    if handover.status != "pending":
        raise HandoverError("Handover is no longer pending.")

    try:
        handover.status = "cancelled"

        record_audit_event(
            "CASE_HANDOVER_CANCELLED",
            "case_handover",
            user_id=sender_id,
            case_id=handover.case_id,
            entity_id=handover.id,
        )

        db.session.commit()
        return handover

    except Exception:
        db.session.rollback()
        raise
