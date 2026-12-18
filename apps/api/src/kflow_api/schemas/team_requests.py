from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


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
    idempotencyKey: str | None = Field(default=None, min_length=8, max_length=160)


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
    result: str
