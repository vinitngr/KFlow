from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from kflow_core.phone import normalize_phone

ReasonCode = Literal["not_as_described", "schedule_conflict", "access_issue", "duplicate_charge", "financial", "other"]
RefundStatus = Literal["AI_TRIAGE", "MANUAL_REVIEW", "IN_PROCESS", "COMPLETED", "DECLINED"]


class RefundCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    phone: str = Field(min_length=5, max_length=40)
    refundPhone: str | None = Field(None, min_length=5, max_length=40)
    reason: str = Field(min_length=3, max_length=2000)
    reasonCode: ReasonCode = "other"
    courseId: str | None = Field(None, min_length=1, max_length=36)
    courseTitle: str | None = Field(None, min_length=1, max_length=200)
    orderId: str | None = Field(None, min_length=1, max_length=120)
    proof: str = Field("", max_length=2000)
    idempotencyKey: str = Field(min_length=8, max_length=160)

    @field_validator("refundPhone", "courseId", "courseTitle", "orderId", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("phone", "refundPhone")
    @classmethod
    def valid_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        import re
        if not re.fullmatch(r"[+\d\s().-]+", value):
            raise ValueError("Use a phone number including its country code")
        normalized = normalize_phone(value)
        if not 8 <= len(normalized[1:]) <= 15:
            raise ValueError("Phone must contain 8–15 digits")
        return normalized


class RefundAction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["claim", "release", "verify", "approve", "reject", "settle", "review"]
    version: int = Field(ge=1)
    idempotencyKey: str = Field(min_length=8, max_length=160)
    note: str = Field("", max_length=2000)
    orderId: str | None = Field(None, min_length=1, max_length=36)
    identityVerified: bool = False
    proofVerified: bool = False
    amount: int | None = Field(None, gt=0, le=100_000_000)
    settlementReference: str | None = Field(None, min_length=3, max_length=200)


class CheckOut(BaseModel):
    code: str
    passed: bool
    detail: str


class AssessmentOut(BaseModel):
    score: int
    threshold: int
    checks: list[CheckOut]
    policy: dict[str, int | bool]


class NotificationOut(BaseModel):
    status: str
    template: str | None = None
    detail: str


class ActorOut(BaseModel):
    id: str
    name: str


class CommandOut(BaseModel):
    action: str
    actorId: str | None
    actorName: str
    note: str
    createdAt: datetime


class RefundOut(BaseModel):
    id: str
    phone: str
    conversationPhone: str
    contactId: str | None
    contactName: str | None
    kippsContactId: str | None
    contactMatch: str
    orderId: str | None
    enrollmentId: str | None
    orderPaidAt: datetime | None
    refundWindowEndsAt: datetime | None
    outsideRefundWindow: bool
    progressLimit: int
    progressOverLimit: bool
    processingDueAt: datetime | None
    processingOverdue: bool
    submittedOrder: str | None
    courseId: str | None
    courseTitle: str
    reasonCode: ReasonCode
    reason: str
    proof: str
    amount: int | None
    progress: int | None
    status: RefundStatus
    version: int
    owner: ActorOut | None
    createdBy: ActorOut | None
    reviewedBy: ActorOut | None
    approvedBy: ActorOut | None
    paidBy: ActorOut | None
    claimedAt: datetime | None
    reviewedAt: datetime | None
    approvedAt: datetime | None
    paidAt: datetime | None
    identityVerified: bool
    proofVerified: bool
    settlementReference: str | None
    decisionNote: str
    assessment: AssessmentOut
    notification: NotificationOut
    history: list[CommandOut]
    createdAt: datetime
    updatedAt: datetime


class RefundList(BaseModel):
    ok: bool = True
    refunds: list[RefundOut]


class RefundOrderOption(BaseModel):
    id: str
    courseId: str
    courseTitle: str
    amount: int
    paidAt: datetime | None
    progress: int | None


class RefundCourseOption(BaseModel):
    id: str
    title: str
    progress: int | None


class RefundOptions(BaseModel):
    ok: bool = True
    contactId: str | None
    contactName: str | None
    phone: str
    orders: list[RefundOrderOption]
    courses: list[RefundCourseOption]


class RefundClaimOut(BaseModel):
    refundId: str
    courseTitle: str
    status: str
    statusLabel: str
    nextStep: str
    submittedAt: datetime
    approvedAt: datetime | None = None
    completedAt: datetime | None = None
    orderId: str | None = None
    amount: int | None = None
    currency: str = "INR"
    reasonCode: str | None = None
    reason: str | None = None
    decisionReason: str | None = None


class RefundToolResult(BaseModel):
    ok: bool = True
    outcome: Literal[
        "created",
        "existing",
        "status",
        "not_found",
        "phone_mismatch",
        "missing_reference",
        "foreign_claim",
        "conflict",
    ]
    message: str
    notes: list[str] = Field(default_factory=list)
    refundId: str | None = None
    courseTitle: str | None = None
    claim: RefundClaimOut | None = None
    claims: list[RefundClaimOut] = Field(default_factory=list)


class RefundStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phone: str = Field(min_length=5, max_length=40)
    requestId: str | None = Field(None, min_length=1, max_length=36)

    @field_validator("requestId", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value
