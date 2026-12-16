"""Agent-facing enrollment/payment tool shapes (Kipps → KFlow).

Phone-locked by design: the WhatsApp number in `X-Phone-Number` is the
conversation identity, so an agent can only ever touch its own learner's data.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from kflow_api.schemas.payments import EnrollmentOrderRequest


class ToolPaymentOrderOut(BaseModel):
    orderId: str
    status: str
    amount: int
    currency: str
    paid: bool
    paidAmount: float | None = None
    paymentUrl: str | None = None
    linkExpiresAt: datetime | None = None
    overdue: bool = False


class ToolEnrollResponse(BaseModel):
    ok: bool = True
    tool: str
    orderId: str
    orderStatus: str
    enrollmentId: str | None = None
    paymentUrl: str | None = None
    # One line the agent can read out to the learner.
    summary: str


class ToolOrderStatusResponse(BaseModel):
    ok: bool = True
    tool: str
    order: ToolPaymentOrderOut | None = None
    summary: str


class ToolOrderRequest(BaseModel):
    """Create an order/payment link or look one up, addressed by phone."""

    phone: str | None = Field(default=None, max_length=40)
    courseId: str | None = Field(default=None, max_length=36)
    orderId: str | None = Field(default=None, max_length=64)
    batchId: str | None = Field(default=None, max_length=36)
    idempotencyKey: str | None = Field(default=None, max_length=200)


class ToolEnrollRequest(EnrollmentOrderRequest):
    """`enroll_learner` input: the shared enroll payload + idempotency key."""

    idempotencyKey: str | None = Field(default=None, max_length=200)
