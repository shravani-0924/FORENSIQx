
"""Secure API endpoints for one-click case handover."""

from uuid import UUID

from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity

from app.extensions import db
from app.models import CaseHandover

from app.services.rbac import require_auth

from app.services.handover_service import (
    initiate_handover,
    accept_handover,
    reject_handover,
    cancel_handover,
    HandoverError,
)

handover_bp = Blueprint("handover", __name__)


def current_user_id():
    return UUID(str(get_jwt_identity()))


def serialize_handover(item):
    return {
        "id": str(item.id),
        "case_id": str(item.case_id),
        "sender_id": str(item.sender_id),
        "receiver_id": str(item.receiver_id),
        "status": item.status,
        "expires_at": item.expires_at.isoformat(),
        "created_at": item.created_at.isoformat(),
        "accepted_at": (
            item.accepted_at.isoformat()
            if item.accepted_at else None
        ),
        "message": item.message,
    }


@handover_bp.post("/initiate")
@require_auth
def initiate():
    data = request.get_json(silent=True) or {}

    try:
        handover, token = initiate_handover(
            case_id=UUID(data["case_id"]),
            sender_id=current_user_id(),
            receiver_id=UUID(data["receiver_id"]),
            message=data.get("message"),
        )

        return jsonify({
            "success": True,
            "handover_id": str(handover.id),
            "status": handover.status,
            "expires_at": handover.expires_at.isoformat(),
            "one_time_token": token,
            "warning": "Share this token securely. It is shown only once.",
        }), 201

    except (KeyError, ValueError, TypeError):
        return jsonify({
            "success": False,
            "message": "Invalid request.",
        }), 400

    except HandoverError as exc:
        return jsonify({
            "success": False,
            "message": str(exc),
        }), 400


@handover_bp.get("")
@require_auth
def list_handovers():
    user_id = current_user_id()

    records = db.session.query(CaseHandover).filter(
        (CaseHandover.sender_id == user_id)
        | (CaseHandover.receiver_id == user_id)
    ).order_by(CaseHandover.created_at.desc()).all()

    return jsonify({
        "success": True,
        "handovers": [
            serialize_handover(item) for item in records
        ],
    }), 200


@handover_bp.get("/<uuid:handover_id>")
@require_auth
def get_handover(handover_id):
    user_id = current_user_id()

    item = db.session.get(CaseHandover, handover_id)

    if not item or user_id not in (
        item.sender_id,
        item.receiver_id,
    ):
        return jsonify({
            "success": False,
            "message": "Handover not found.",
        }), 404

    return jsonify({
        "success": True,
        "handover": serialize_handover(item),
    }), 200


@handover_bp.post("/<uuid:handover_id>/accept")
@require_auth
def accept(handover_id):
    data = request.get_json(silent=True) or {}

    try:
        handover = accept_handover(
            handover_id,
            current_user_id(),
            data["token"],
        )

        return jsonify({
            "success": True,
            "handover_id": str(handover.id),
            "status": handover.status,
        }), 200

    except (KeyError, ValueError, TypeError):
        return jsonify({
            "success": False,
            "message": "Invalid request.",
        }), 400

    except HandoverError as exc:
        return jsonify({
            "success": False,
            "message": str(exc),
        }), 400


@handover_bp.post("/<uuid:handover_id>/reject")
@require_auth
def reject(handover_id):
    try:
        handover = reject_handover(
            handover_id,
            current_user_id(),
        )

        return jsonify({
            "success": True,
            "status": handover.status,
        }), 200

    except HandoverError as exc:
        return jsonify({
            "success": False,
            "message": str(exc),
        }), 400


@handover_bp.post("/<uuid:handover_id>/cancel")
@require_auth
def cancel(handover_id):
    try:
        handover = cancel_handover(
            handover_id,
            current_user_id(),
        )

        return jsonify({
            "success": True,
            "status": handover.status,
        }), 200

    except HandoverError as exc:
        return jsonify({
            "success": False,
            "message": str(exc),
        }), 400
