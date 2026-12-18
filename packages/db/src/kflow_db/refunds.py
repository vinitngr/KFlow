"""Refund records and durable command receipts; independent of the activity feed."""
from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow
from .organization import DEFAULT_ORG_ID


class RefundRequest(Base):
    __tablename__ = "refund_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: f"RFD-{uuid4().hex[:16]}")
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), default=DEFAULT_ORG_ID)
    phone: Mapped[str] = mapped_column(String(40), index=True)
    conversation_phone: Mapped[str] = mapped_column(String(40), index=True)
    contact_id: Mapped[str | None] = mapped_column(ForeignKey("contacts.id", ondelete="SET NULL"))
    kipps_contact_id: Mapped[str | None] = mapped_column(String(100))
    contact_match: Mapped[str] = mapped_column(String(30), default="unavailable")
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    # One claim per verified order, including settled/declined cases. Review an
    # existing declined case instead of allowing a second payout path.
    order_key: Mapped[str | None] = mapped_column(String(36), unique=True)
    intake_key: Mapped[str] = mapped_column(String(64), unique=True)
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    submitted_order: Mapped[str | None] = mapped_column(String(120))
    course_id: Mapped[str | None] = mapped_column(String(36))
    course_title: Mapped[str] = mapped_column(String(200), default="Unverified course")
    reason_code: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(Text)
    proof: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[int | None] = mapped_column(Integer)
    progress: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="MANUAL_REVIEW", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    paid_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    identity_verified: Mapped[bool] = mapped_column(default=False)
    proof_verified: Mapped[bool] = mapped_column(default=False)
    settlement_reference: Mapped[str | None] = mapped_column(String(200), unique=True)
    decision_note: Mapped[str] = mapped_column(Text, default="")
    checks: Mapped[dict] = mapped_column(JSON, default=dict)
    notification: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RefundCommand(Base):
    __tablename__ = "refund_commands"
    __table_args__ = (UniqueConstraint("refund_id", "idempotency_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), default=DEFAULT_ORG_ID)
    refund_id: Mapped[str] = mapped_column(ForeignKey("refund_requests.id"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(200))
    request_hash: Mapped[str] = mapped_column(String(64))
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_name: Mapped[str] = mapped_column(String(160))
    action: Mapped[str] = mapped_column(String(30))
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
