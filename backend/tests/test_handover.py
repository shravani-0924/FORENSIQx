
"""Phase 8 tests: secure one-click case handover."""

from datetime import timedelta, timezone

import pytest

from app.models import User, InvestigationCase
from app.models.base import utc_now
from app.services.handover_service import (
    initiate_handover,
    accept_handover,
    reject_handover,
    cancel_handover,
    HandoverError,
)


def normalize_utc(value):
    """Normalize SQLite's timezone-naive datetime to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def create_user(db_session, name, email, role="investigator"):
    user = User(
        name=name,
        email=email,
        role=role,
        account_status="active",
    )
    user.set_password("ForensiQx!2026")
    db_session.add(user)
    db_session.commit()
    return user


def create_case(db_session, owner):
    case = InvestigationCase(
        case_number="CASE-HANDOVER-001",
        title="Handover Security Test",
        created_by_id=owner.id,
    )
    db_session.add(case)
    db_session.commit()
    return case


def create_handover(db_session):
    sender = create_user(
        db_session, "Sender", "sender@handover.test"
    )
    receiver = create_user(
        db_session, "Receiver", "receiver@handover.test"
    )
    case = create_case(db_session, sender)

    handover, token = initiate_handover(
        case.id,
        sender.id,
        receiver.id,
        "Please review this case.",
    )

    return sender, receiver, case, handover, token


def test_initiate_handover_stores_hash_not_plaintext(db_session):
    sender = create_user(
        db_session, "Sender", "sender1@handover.test"
    )
    receiver = create_user(
        db_session, "Receiver", "receiver1@handover.test"
    )
    case = create_case(db_session, sender)

    handover, token = initiate_handover(
        case.id, sender.id, receiver.id
    )

    assert handover.status == "pending"
    assert handover.case_id == case.id
    assert handover.sender_id == sender.id
    assert handover.receiver_id == receiver.id
    assert handover.token_hash != token
    assert len(handover.token_hash) == 64

    assert normalize_utc(handover.expires_at) > utc_now()


def test_sender_cannot_handover_case_to_self(db_session):
    sender = create_user(
        db_session, "Sender", "sender2@handover.test"
    )
    case = create_case(db_session, sender)

    with pytest.raises(HandoverError):
        initiate_handover(case.id, sender.id, sender.id)


def test_valid_handover_acceptance_assigns_case(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    accepted = accept_handover(
        handover.id, receiver.id, token
    )

    db_session.refresh(case)

    assert accepted.status == "accepted"
    assert accepted.accepted_at is not None
    assert case.assigned_investigator_id == receiver.id


def test_invalid_token_cannot_accept_handover(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    with pytest.raises(HandoverError):
        accept_handover(
            handover.id, receiver.id, "incorrect-token"
        )

    db_session.refresh(case)
    db_session.refresh(handover)

    assert handover.status == "pending"
    assert case.assigned_investigator_id is None


def test_handover_token_is_single_use(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    accept_handover(handover.id, receiver.id, token)

    with pytest.raises(HandoverError):
        accept_handover(handover.id, receiver.id, token)


def test_expired_handover_cannot_be_accepted(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    handover.expires_at = utc_now() - timedelta(minutes=1)
    db_session.commit()

    with pytest.raises(HandoverError):
        accept_handover(handover.id, receiver.id, token)

    db_session.refresh(handover)
    assert handover.status == "expired"


def test_only_receiver_can_reject_handover(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    with pytest.raises(HandoverError):
        reject_handover(handover.id, sender.id)

    rejected = reject_handover(handover.id, receiver.id)

    assert rejected.status == "rejected"


def test_only_sender_can_cancel_handover(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    with pytest.raises(HandoverError):
        cancel_handover(handover.id, receiver.id)

    cancelled = cancel_handover(handover.id, sender.id)

    assert cancelled.status == "cancelled"


def test_rejected_handover_cannot_be_accepted(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    reject_handover(handover.id, receiver.id)

    with pytest.raises(HandoverError):
        accept_handover(handover.id, receiver.id, token)


def test_cancelled_handover_cannot_be_reused(db_session):
    sender, receiver, case, handover, token = create_handover(
        db_session
    )

    cancel_handover(handover.id, sender.id)

    with pytest.raises(HandoverError):
        accept_handover(handover.id, receiver.id, token)
