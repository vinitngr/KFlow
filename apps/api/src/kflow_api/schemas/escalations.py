from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EscalateInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    phone: str = Field(min_length=5, max_length=40)
    summary: str = Field(min_length=5, max_length=1000)
    tags: list[str] = Field(default_factory=list, max_length=12)
    priority: str = Field(default="normal", pattern="^(normal|high|urgent)$")
    learnerName: str | None = Field(default=None, max_length=120)
    idempotencyKey: str = Field(min_length=8, max_length=120)

    @field_validator("tags", mode="before")
    @classmethod
    def _coerce_tags(cls, value: object) -> object:
        if isinstance(value, str):
            return [tag.strip() for tag in value.split(",") if tag.strip()]
        return value

    @field_validator("learnerName", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class EscalateOutput(BaseModel):
    ok: bool = True
    outcome: str | None = None
    message: str
    escalationId: str | None = None
    status: str | None = None
    assignedTo: str | None = None
    phone: str | None = None


class NotificationOut(BaseModel):
    id: int
    kind: str
    title: str
    body: str
    targetUrl: str | None
    subjectId: str | None
    createdAt: datetime
    readAt: datetime | None
    # Present on escalation notifications so the inbox can show live state
    # (unassigned | assigned | picked_up | resolved) without another request.
    escalationStatus: str | None = None
    canResolve: bool = False


class NotificationListOut(BaseModel):
    ok: bool = True
    notifications: list[NotificationOut]


class NotificationActionOut(BaseModel):
    ok: bool = True
    notification: NotificationOut


class PickupOut(BaseModel):
    ok: bool = True
    status: str


class ResolveOut(BaseModel):
    ok: bool = True
    status: str
