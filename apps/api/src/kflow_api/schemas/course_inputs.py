"""Course request models.

Validated at the route boundary so services can trust their input. Wire JSON is
camelCase; DB columns are snake_case and only serializers/services see them.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

BatchStatus = Literal["enrolling", "active", "paused", "completed"]
AttendanceMark = Literal["present", "absent", "excused"]
LearnerSource = Literal["order", "demo", "manual"]
DemoAction = Literal["approve", "waitlist", "reject", "mark_attended"]


class CourseHolidayInput(BaseModel):
    date: date
    label: str = Field(default="", max_length=120)


class CourseScheduleInput(BaseModel):
    startDate: date
    endDate: date
    days: list[int] = Field(default_factory=list)
    # HH:mm, 24-hour local time.
    startTime: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    durationMinutes: int = Field(ge=0, le=600)
    timezone: str = Field(min_length=1, max_length=60)
    meetUrl: str | None = Field(default=None, max_length=500)
    holidays: list[CourseHolidayInput] = Field(default_factory=list)

    @field_validator("days")
    @classmethod
    def _normalize_days(cls, value: list[int]) -> list[int]:
        if any(day < 0 or day > 6 for day in value):
            raise ValueError("days must be weekdays 0..6 (0=Sunday)")
        return sorted(set(value))


class CourseBatchInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    capacity: int = Field(default=0, ge=0, le=10000)
    mentor: str | None = Field(default=None, max_length=120)
    schedule: CourseScheduleInput


class BatchCreateRequest(CourseBatchInput):
    """A batch added after the course already exists."""


class BatchPatchRequest(BaseModel):
    """Partial batch update. Only fields present in the body are applied."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    capacity: int | None = Field(default=None, ge=0, le=10000)
    mentor: str | None = Field(default=None, max_length=120)
    status: BatchStatus | None = None
    # Replaces the whole schedule when present (the dashboard edits it as one form).
    schedule: CourseScheduleInput | None = None


class SyllabusModuleInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    topics: list[str] = Field(default_factory=list, max_length=64)
    sessions: int = Field(default=0, ge=0, le=500)
    status: Literal["published", "draft"] = "draft"


class SyllabusModuleRequest(SyllabusModuleInput):
    """Append a module to a course syllabus."""


class CourseDemoInput(BaseModel):
    enabled: bool = False
    maxPerLearner: int = Field(default=1, ge=0, le=100)
    capacity: int = Field(default=0, ge=0, le=10000)
    meetUrl: str | None = Field(default=None, max_length=500)
    nextSession: datetime | None = None


class DemoPatchRequest(BaseModel):
    """Partial demo-policy update; absent fields keep their stored value."""

    enabled: bool | None = None
    maxPerLearner: int | None = Field(default=None, ge=0, le=100)
    capacity: int | None = Field(default=None, ge=0, le=10000)
    meetUrl: str | None = Field(default=None, max_length=500)
    nextSession: datetime | None = None


class CourseAssetInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: str = Field(min_length=1, max_length=40)
    # What the file is for; helps admins and the agent pick the right asset.
    description: str | None = Field(default=None, max_length=500)
    size: str | None = Field(default=None, max_length=40)
    url: str | None = Field(default=None, max_length=500)


class AssetRequest(CourseAssetInput):
    """Register one course asset (metadata only for now)."""


class CourseCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    # Category/mode stay free text: the dashboard constrains the vocabulary,
    # the API rejects only empty or oversized values.
    category: str = Field(default="Tech", min_length=1, max_length=40)
    mode: str = Field(default="Online", min_length=1, max_length=40)
    level: str | None = Field(default=None, max_length=40)
    language: str | None = Field(default=None, max_length=80)
    instructor: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    tags: list[str] = Field(default_factory=list, max_length=64)
    price: int = Field(default=0, ge=0)
    seats: int = Field(default=0, ge=0, le=100000)
    durationWeeks: int = Field(default=0, ge=0, le=520)
    batches: list[CourseBatchInput] = Field(default_factory=list, max_length=50)
    syllabus: list[SyllabusModuleInput] = Field(default_factory=list, max_length=500)
    demo: CourseDemoInput | None = None
    assets: list[CourseAssetInput] = Field(default_factory=list, max_length=200)
    demandId: str | None = Field(default=None, max_length=36)
    # false → Draft, true → Live.
    publish: bool = False


class CoursePatchRequest(BaseModel):
    """Partial course metadata update. Absent fields keep their stored value;
    nullable fields may be explicitly cleared with `null`."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=40)
    mode: str | None = Field(default=None, min_length=1, max_length=40)
    level: str | None = Field(default=None, max_length=40)
    language: str | None = Field(default=None, max_length=80)
    instructor: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = Field(default=None, max_length=64)
    price: int | None = Field(default=None, ge=0)
    seats: int | None = Field(default=None, ge=0, le=100000)
    durationWeeks: int | None = Field(default=None, ge=0, le=520)


class EnrollmentCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=40)
    email: EmailStr | None = None
    batchId: str | None = Field(default=None, max_length=36)
    source: LearnerSource = "manual"
    enrolledAt: date | None = None


class LearnerBatchAssignRequest(BaseModel):
    batchId: str | None = Field(default=None, max_length=36)


class AttendanceUpsertRequest(BaseModel):
    learnerId: str = Field(min_length=1, max_length=36)
    date: date
    mark: AttendanceMark


class DemoJoinerCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=40)
    email: EmailStr | None = None
    source: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=2000)
    preferredBatchId: str | None = Field(default=None, max_length=36)
    assignedSeat: str | None = Field(default=None, max_length=200)


class DemoDecisionRequest(BaseModel):
    action: DemoAction
    batchId: str | None = Field(default=None, max_length=36)
