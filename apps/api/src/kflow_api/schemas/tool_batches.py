"""Our inbound batch details + class access contract."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


BatchSection = Literal["overview", "schedule", "holidays", "seats", "access", "all"]


class ToolBatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    batchId: str = Field(min_length=1, max_length=36)
    phone: str | None = Field(default=None, min_length=5, max_length=40)
    section: BatchSection = "overview"


class ToolBatchScheduleOut(BaseModel):
    days: list[int] = Field(default_factory=list)
    startTime: str | None = None
    durationMinutes: int = 0
    timezone: str | None = None
    startDate: date | None = None
    endDate: date | None = None
    nextSession: str | None = None


class ToolBatchSeatsOut(BaseModel):
    capacity: int
    enrolled: int
    seatsLeft: int | None = None


class ToolBatchHolidayOut(BaseModel):
    date: str
    label: str = ""


class ToolBatchAccessOut(BaseModel):
    allowed: bool
    reason: str
    meetUrl: str | None = None


class ToolBatchResponse(BaseModel):
    ok: bool = True
    batchId: str
    batchName: str
    status: str
    courseId: str
    courseTitle: str
    mentor: str | None = None
    section: str
    schedule: ToolBatchScheduleOut | None = None
    seats: ToolBatchSeatsOut | None = None
    holidays: list[ToolBatchHolidayOut] | None = None
    nextSession: str | None = None
    access: ToolBatchAccessOut | None = None
    note: str | None = None
