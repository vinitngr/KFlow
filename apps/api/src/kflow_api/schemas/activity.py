from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, JsonValue

from kflow_api.schemas.auth import OkResponse


class ActivityActorOut(BaseModel):
    type: str
    id: str | None = None
    name: str | None = None
    email: str | None = None
    role: str | None = None
    hue: str | None = None


class ActivitySubjectOut(BaseModel):
    type: str | None = None
    id: str | None = None
    label: str | None = None


class ActivityEventOut(BaseModel):
    id: str
    type: str
    category: str
    severity: str
    summary: str
    actor: ActivityActorOut
    subject: ActivitySubjectOut
    # Open JSON bag, shaped per event type in docs/activity.md.
    meta: dict[str, JsonValue]
    count: int
    firstAt: datetime
    lastAt: datetime


class ActivityListResponse(OkResponse):
    events: list[ActivityEventOut]
    total: int
    limit: int
    offset: int


class ActivityActorListResponse(OkResponse):
    actors: list[ActivityActorOut]
