"""Agent-facing course lookup shapes.

These are deliberately narrower than `CourseOut`: Kipps gets what it needs to
answer a learner (schedule, seats left, demo link, syllabus) and never sees
learner PII or internal analytics.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from kflow_api.schemas.course_outputs import CourseAssetOut, CourseDemoOut, SyllabusModuleOut


class ToolBatchOut(BaseModel):
    id: str
    name: str
    status: str
    capacity: int
    enrolled: int
    # null means the batch has no configured cap.
    seatsLeft: int | None = None
    startDate: date | None = None
    endDate: date | None = None
    days: list[int] = Field(default_factory=list)
    startTime: str | None = None
    durationMinutes: int = 0
    timezone: str | None = None
    meetUrl: str | None = None


class ToolCourseOut(BaseModel):
    id: str
    title: str
    category: str
    mode: str
    level: str | None = None
    language: str | None = None
    instructor: str | None = None
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    price: int
    currency: str = "INR"
    durationWeeks: int
    status: str
    batches: list[ToolBatchOut] = Field(default_factory=list)
    demo: CourseDemoOut
    syllabus: list[SyllabusModuleOut] = Field(default_factory=list)
    files: list[CourseAssetOut] = Field(default_factory=list)


class ToolCourseSummaryOut(BaseModel):
    """Slim list row: what the agent needs to browse/quote, nothing more.

    Schedule, syllabus, demo and files live on `get_course` (the detail call).
    """

    id: str
    title: str
    category: str
    mode: str
    level: str | None = None
    language: str | None = None
    instructor: str | None = None
    price: int
    currency: str = "INR"
    durationWeeks: int
    # Free seats across open batches; null when no batch has a cap.
    seatsLeft: int | None = None
    nextStart: date | None = None


class ToolCourseListResponse(BaseModel):
    ok: bool = True
    courses: list[ToolCourseSummaryOut]


class ToolCourseDetailResponse(BaseModel):
    ok: bool = True
    course: ToolCourseOut
