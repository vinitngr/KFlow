from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, utcnow
from .organization import DEFAULT_ORG_ID

# ---------------------------------------------------------------------------
# Payments / orders domain
#
# An order is the money anchor for an enrollment. It is created before payment
# (status "pending"), carries the provider's payment-link metadata, and flips
# to "paid" only when the provider webhook (or a verified reconciliation) says
# so. `payment_events` stores every verified inbound webhook keyed by provider
# event id, which makes retries idempotent.
# ---------------------------------------------------------------------------


class Order(Base):
    """One payment attempt/order for enrolling a contact in a course.

    Amounts are stored in whole rupees (matching `courses.price`); the payment
    gateway adapter converts to paise when calling Razorpay.
    """

    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    contact_id: Mapped[str] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    batch_id: Mapped[str | None] = mapped_column(
        ForeignKey("course_batches.id", ondelete="SET NULL"), index=True, nullable=True
    )
    enrollment_id: Mapped[str | None] = mapped_column(
        ForeignKey("enrollments.id", ondelete="SET NULL"), index=True, nullable=True
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    provider: Mapped[str] = mapped_column(
        String(40), nullable=False, default="razorpay"
    )
    # Provider identifiers: Razorpay payment link id (`plink_...`) and the
    # payment id once captured. `payment_url` is the link shown to the learner.
    provider_link_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, unique=True
    )
    payment_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    link_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, index=True
    )
    # Amount actually captured, in currency subunits (paise). Null until paid.
    paid_amount_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Number of replacement payment links created for this order. The initial
    # link is not counted; policy `paymentPolicy.maxLinkRegenerations` caps it.
    link_regeneration_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    # Retry guard for side-effecting tool/admin calls; nullable for manual rows.
    idempotency_key: Mapped[str | None] = mapped_column(
        String(200), nullable=True, unique=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    contact: Mapped["Contact"] = relationship("Contact")
    course: Mapped["Course"] = relationship("Course")
    batch: Mapped["CourseBatch | None"] = relationship("CourseBatch")
    enrollment: Mapped["Enrollment | None"] = relationship("Enrollment")


class PaymentEvent(Base):
    """Verified inbound payment webhook, deduped by (provider, event_id)."""

    __tablename__ = "payment_events"
    __table_args__ = (
        UniqueConstraint(
            "provider", "event_id", name="uq_payment_event_provider_event"
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    provider: Mapped[str] = mapped_column(
        String(40), nullable=False, default="razorpay"
    )
    event_id: Mapped[str] = mapped_column(String(160), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    order_id: Mapped[str | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), index=True, nullable=True
    )
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    received_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )

    order: Mapped["Order | None"] = relationship("Order")


if TYPE_CHECKING:
    from .courses import Contact, Course, CourseBatch, Enrollment
