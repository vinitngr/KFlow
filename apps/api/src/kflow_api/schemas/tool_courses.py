"""Agent-facing course lookup shapes (Kipps -> KFlow).

Both tools are read-only and live-courses-only. Responses are structured JSON
fields so the Kipps agent gets clean data instead of server-formatted text.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class ToolSearchCoursesRequest(BaseModel):
    query: str | None = Field(default=None, max_length=200)
    mode: str | None = Field(default=None, max_length=40)
    level: str | None = Field(default=None, max_length=40)
    category: str | None = Field(default=None, max_length=40)


class ToolGetCourseRequest(BaseModel):
    courseId: str = Field(min_length=1, max_length=36)
    section: Literal["overview", "batches", "syllabus", "demo", "all"] = "overview"


class ToolCourseSummaryOut(BaseModel):
    id: str
    title: str
    mode: str
    level: str | None = None
    price: int
    currency: str = "INR"
    durationWeeks: int
    seatsLeft: int | None = None
    seatsTotal: int | None = None
    nextBatchStart: date | None = None
    demoAvailable: bool = False
    description: str | None = None


class ToolCourseBatchOut(BaseModel):
    id: str
    name: str
    status: str
    capacity: int
    enrolled: int = 0
    seatsLeft: int | None = None
    startDate: date | None = None
    endDate: date | None = None
    days: list[int] = Field(default_factory=list)
    startTime: str | None = None
    durationMinutes: int = 0
    timezone: str | None = None


class ToolCourseSyllabusOut(BaseModel):
    order: int
    title: str
    summary: str | None = None


class ToolCourseDemoOut(BaseModel):
    enabled: bool
    capacity: int
    seatsLeft: int | None = None
    nextSession: str | None = None


class ToolSearchCoursesResponse(BaseModel):
    ok: bool = True
    courses: list[ToolCourseSummaryOut] = Field(default_factory=list)
    message: str | None = None


class ToolGetCourseResponse(BaseModel):
    ok: bool = True
    courseId: str
    title: str
    section: Literal["overview", "batches", "syllabus", "demo", "all"]
    overview: ToolCourseSummaryOut | None = None
    batches: list[ToolCourseBatchOut] | None = None
    nextBatchStart: date | None = None
    syllabus: list[ToolCourseSyllabusOut] | None = None
    demo: ToolCourseDemoOut | None = None
