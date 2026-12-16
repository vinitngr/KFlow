"""Admin enrollment/payment wire models.

Rows mix three shapes on purpose: an enrollment with its order, an order-only
row (seat hold disabled), and manual enrollments without any order. One shape
keeps the dashboard simple; `kind` says which one a row is.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.auth import OkResponse


class OrderOut(BaseModel):
    id: str
    status: str
    amount: int
    currency: str
    provider: str
    paymentUrl: str | None = None
    linkExpiresAt: datetime | None = None
    linkRegenerations: int = 0
    # Amount actually captured, converted to whole currency units.
    paidAmount: float | None = None
    paidAt: datetime | None = None
    # True when the order is unpaid past the grace period (link expiry + days).
    overdue: bool = False
    graceEndsAt: datetime | None = None
    expiresAt: datetime | None = None


class EnrollmentRowActions(BaseModel):
    canRegenerateLink: bool
    canMarkPaid: bool
    canDrop: bool
    hasPaymentLink: bool


class EnrollmentRowOut(BaseModel):
    id: str
    kind: Literal["enrollment", "order"]
    name: str
    phone: str
    email: str | None = None
    courseId: str
    courseTitle: str
    price: int
    batchId: str | None = None
    batchName: str | None = None
    enrolledAt: datetime | None = None
    progress: int = 0
    status: str
    source: str
    order: OrderOut | None = None
    classAccess: bool
    actions: EnrollmentRowActions


class EnrollmentCounts(BaseModel):
    total: int
    paid: int
    awaiting: int
    overdue: int
    dropped: int


class EnrollmentListResponse(OkResponse):
    rows: list[EnrollmentRowOut]
    counts: EnrollmentCounts


class EnrollmentOrderRequest(BaseModel):
    """Create (or reuse) an enrollment + payment order.

    Shared by the admin API and the agent tools. `phone` may be absent on tool
    calls in production, where the conversation header is the identity.
    """

    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    email: EmailStr | None = None
    courseId: str = Field(min_length=1, max_length=36)
    batchId: str | None = Field(default=None, max_length=36)
    source: Literal["order", "demo", "manual"] = "order"


class EnrollmentOrderResponse(OkResponse):
    order: OrderOut
    enrollmentId: str | None = None


class PaymentLinkResponse(OkResponse):
    order: OrderOut


class MarkPaidResponse(OkResponse):
    row: EnrollmentRowOut


class DropResponse(OkResponse):
    row: EnrollmentRowOut | None = None
    removedId: str


class WebhookAckResponse(BaseModel):
    """Payment webhook acknowledgement (provider-neutral, our contract)."""

    ok: bool = True
    duplicate: bool = False
    applied: bool = False
    orderStatus: str | None = None
