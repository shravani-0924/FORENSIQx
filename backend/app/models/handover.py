
import enum
import secrets
import hashlib
from datetime import timedelta

from sqlalchemy import ForeignKey, String, Text, DateTime, Enum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.extensions import db
from app.models.base import TimestampMixin, utc_now


class HandoverStatus(enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class CaseHandover(TimestampMixin, db.Model):
    __tablename__ = "case_handovers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investigation_cases.id", ondelete="RESTRICT"),
        nullable=False, index=True
    )

    sender_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    receiver_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )

    expires_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False)

    accepted_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True))

    message: Mapped[str | None] = mapped_column(Text)

    @staticmethod
    def generate_token():
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        return token, token_hash
