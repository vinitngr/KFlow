from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


RequestCategory = Literal[
    "email_change",
    "certificate",
    "payment_receipt",
    "enrollment_change",
    "account_issue",
    "other",
]


class ToolTeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str = Field(min_length=5, max_length=40)
    request: str = Field(min_length=3, max_length=600)
    email: EmailStr | None = Field(default=None, max_length=320)
    category: RequestCategory = "other"
    idempotencyKey: str | None = Field(default=None, max_length=160)

    @field_validator("email", "idempotencyKey", mode="before")
    @classmethod
    def _blank_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value


class RequestActorOut(BaseModel):
    id: str
    name: str


class TeamRequestOut(BaseModel):
    id: str
    learnerName: str | None
    phone: str
    email: str | None
    conversationId: str | None
    category: str
    request: str
    status: Literal["open", "resolved"]
    resolvedBy: RequestActorOut | None
    resolvedAt: str | None
    createdAt: str
    updatedAt: str


class TeamRequestList(BaseModel):
    requests: list[TeamRequestOut]


class ToolTeamRequestResult(BaseModel):
    ok: Literal[True] = True
    outcome: str = "logged"
    requestId: str | None = None
    status: str | None = None
    message: str
