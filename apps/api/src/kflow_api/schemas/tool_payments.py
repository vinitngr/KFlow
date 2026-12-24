"""Agent-facing enrollment/payment tool shapes (Kipps → KFlow).

Phone-locked by design: the conversation phone arrives in the `phone` tool
argument (Kipps injects it into the agent prompt) or `X-Phone-Number`, so an
agent can only ever touch its own learner's data. Responses carry the decision,
not the internals: `summary` tells the agent what to say/do next, and the fields
are only what a learner can act on.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from kflow_api.schemas.payments import EnrollmentOrderRequest


class ToolPaymentOrderOut(BaseModel):
    orderId: str
    status: str
    amount: int
    currency: str
    paid: bool
    paymentUrl: str | None = None


class ToolEnrollResponse(BaseModel):
    ok: bool = True
    tool: str
    outcome: Literal["payment_ready", "already_enrolled", "not_allowed"] = "payment_ready"
    orderId: str | None = None
    orderStatus: str | None = None
    paymentUrl: str | None = None
    # One line telling the agent what to do next (share the link, regenerate, …).
    summary: str


class ToolOrderStatusResponse(BaseModel):
    ok: bool = True
    tool: str
    order: ToolPaymentOrderOut | None = None
    summary: str


class ToolOrderRequest(BaseModel):
    """Create an order/payment link or look one up, addressed by phone.

    `phone` is the normal production path (the agent reads it from the Kipps
    prompt). `X-Phone-Number` is still honoured when present; a mismatch is
    rejected.
    """

    phone: str | None = Field(default=None, max_length=40)
    courseId: str | None = Field(default=None, max_length=36)
    orderId: str | None = Field(default=None, max_length=64)
    batchId: str | None = Field(default=None, max_length=36)
    idempotencyKey: str | None = Field(default=None, max_length=200)


class ToolEnrollRequest(EnrollmentOrderRequest):
    """`enroll_learner` input. `idempotencyKey` is for provider retries only —
    the agent does not need to send one: re-running for the same learner reuses
    the pending order instead of duplicating it.

    `email` is required for the agent tool: there is no calendar invite flow,
    the mentor admits the learner in Google Meet using this email.

    Kipps may omit `name` or send an empty string for optional arguments, so
    the tool stays tolerant and resolves the learner name from the existing
    contact / email instead of rejecting the call.
    """

    name: str | None = Field(default=None, max_length=120)
    email: EmailStr = Field(
        description="Learner email used for the Google Meet allow-list and payment link."
    )
    idempotencyKey: str | None = Field(default=None, max_length=200)

    @field_validator("name", "phone", "batchId", "idempotencyKey", mode="before")
    @classmethod
    def _blank_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value
