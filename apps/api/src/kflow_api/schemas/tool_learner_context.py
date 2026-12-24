"""Read-only, conversation-scoped learner lookup contract."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ToolLearnerContextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    phone: str = Field(min_length=5, max_length=40)
    section: Literal["summary", "courses", "demos", "payments", "refunds", "all"] = "summary"
    query: str | None = Field(default=None, min_length=1, max_length=200)
    courseId: str | None = Field(default=None, min_length=1, max_length=36)
    limit: int = Field(default=5, ge=1, le=20)
    # Structured JSON is the agent-facing default. `text` remains available as
    # an explicit opt-in for debugging.
    format: Literal["text", "json"] = "json"

    @model_validator(mode="before")
    @classmethod
    def _empty_strings_to_defaults(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value
        data = dict(value)
        for key in ("section", "query", "courseId", "limit", "format"):
            if key in data and isinstance(data[key], str) and not data[key].strip():
                del data[key]  # use model default / None
        return data

    @model_validator(mode="after")
    def one_filter(self):
        if self.query and self.courseId:
            raise ValueError("Use query or courseId, not both")
        return self


class LearnerEnrollment(BaseModel):
    enrollmentId: str
    status: str
    batchId: str | None = None
    batchName: str | None = None
    schedule: str | None = None
    timezone: str | None = None
    progress: int | None = None


class LearnerDemo(BaseModel):
    registrationId: str
    status: str
    preferredBatchId: str | None = None
    preferredBatchName: str | None = None
    nextSession: datetime | None = None
    attendanceCount: int
    allowanceRemaining: int | None = None


class LearnerPayment(BaseModel):
    orderId: str
    status: str
    amount: int
    currency: str
    paidAt: datetime | None = None


class LearnerRefund(BaseModel):
    refundId: str
    orderId: str | None = None
    status: str
    amount: int | None = None
    currency: str | None = None
    submittedAt: datetime
    updatedAt: datetime
    nextStep: str


class LearnerCourseMatch(BaseModel):
    courseId: str
    courseTitle: str
    statusSummary: str
    enrollmentCount: int
    demoCount: int
    paymentCount: int
    refundCount: int
    enrollments: list[LearnerEnrollment] | None = None
    demos: list[LearnerDemo] | None = None
    payments: list[LearnerPayment] | None = None
    refunds: list[LearnerRefund] | None = None
    hasMoreEnrollments: bool | None = None
    hasMoreDemos: bool | None = None
    hasMorePayments: bool | None = None
    hasMoreRefunds: bool | None = None


class ToolLearnerContextResponse(BaseModel):
    ok: bool = True
    found: bool
    # `matches` is populated for the default structured JSON mode. `result`
    # carries rendered text only when `format="text"` is requested explicitly.
    result: str | None = None
    matches: list[LearnerCourseMatch] | None = None
    hasMore: bool = False
    asOf: datetime
    summary: str
    notes: list[str] = Field(default_factory=list)
