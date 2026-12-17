"""Course response models.

Wire JSON is camelCase to match `apps/dashboard/lib/types.ts`. These are the
shapes the dashboard and (later) the Kipps tools read; serializers that build
them live in `services/courses.py`.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from kflow_api.schemas.auth import OkResponse


class CourseHolidayOut(BaseModel):
    date: date
    label: str = ""


class CourseScheduleOut(BaseModel):
    """A batch calendar. Nulls mean "not scheduled yet" for draft batches."""

    startDate: date | None = None
    endDate: date | None = None
    # 0=Sunday … 6=Saturday (matches JS Date#getDay).
    days: list[int] = Field(default_factory=list)
    startTime: str | None = None
    durationMinutes: int = 0
    timezone: str | None = None
    meetUrl: str | None = None
    holidays: list[CourseHolidayOut] = Field(default_factory=list)


class CourseBatchOut(BaseModel):
    id: str
    name: str
    schedule: CourseScheduleOut
    capacity: int
    enrolled: int = 0
    mentor: str | None = None
    status: str
    # Schedule progress (0–100) from the batch lifecycle; null when the
    # calendar has no end date or schedule to measure against.
    progress: int | None = None


class SyllabusModuleOut(BaseModel):
    id: str
    order: int
    title: str
    summary: str | None = None
    topics: list[str] = Field(default_factory=list)
    sessions: int = 0
    status: str


class CourseLearnerOut(BaseModel):
    # The id is the enrollment id: a contact enrolled in two courses has two
    # learners, one per course.
    id: str
    name: str
    email: str | None = None
    phone: str
    enrolledAt: date
    progress: int
    currentModule: int
    lastActiveAt: date | None = None
    status: str
    source: str
    # Latest order for this contact+course: paid, unpaid (pending/failed), or
    # none for manual enrollments with no payment order.
    paymentStatus: Literal["paid", "unpaid", "none"] = "none"
    batchId: str | None = None
    # Session date (YYYY-MM-DD) → mark, written by the mentor.
    attendance: dict[str, str] = Field(default_factory=dict)


class DemoAttendanceOut(BaseModel):
    date: date
    attended: bool


class DemoJoinerOut(BaseModel):
    id: str
    name: str
    phone: str
    email: str | None = None
    requestedAt: datetime
    source: str | None = None
    note: str | None = None
    assignedSeat: str | None = None
    preferredBatchId: str | None = None
    history: list[DemoAttendanceOut] = Field(default_factory=list)
    status: str


class CourseDemoOut(BaseModel):
    enabled: bool
    # Fixed demo classes one learner may attend before an admin must approve.
    maxPerLearner: int
    capacity: int
    meetUrl: str | None = None
    nextSession: datetime | None = None
    # Derived: joiners currently pending or approved, not a stored column.
    assigned: int = 0


class CourseAssetOut(BaseModel):
    id: str
    name: str
    kind: str
    description: str | None = None
    size: str | None = None
    # No chunking/embedding pipeline yet; these read from `extra` so a future
    # knowledge base can fill them without a schema change.
    chunks: int = 0
    status: str = "pending"


class CourseDropOut(BaseModel):
    """Highest drop-off module. `m=-1` means "no analytics computed yet"."""

    m: int = -1
    name: str = ""


class CourseOut(BaseModel):
    id: str
    title: str
    # `cat` matches the dashboard wire type; stored as `courses.category`.
    cat: str
    mode: str
    price: int
    status: str
    enrolled: int = 0
    prog: int = 0
    comp: int = 0
    rating: float = 0.0
    modules: int = 0
    drop: CourseDropOut = Field(default_factory=CourseDropOut)
    dist: list[int] = Field(default_factory=list)
    stalled: int = 0
    demand: str | None = None
    files: list[CourseAssetOut] = Field(default_factory=list)
    bannerUrl: str | None = None
    description: str | None = None
    level: str | None = None
    language: str | None = None
    tags: list[str] = Field(default_factory=list)
    instructor: str | None = None
    durationWeeks: int = 0
    seats: int = 0
    batches: list[CourseBatchOut] = Field(default_factory=list)
    syllabus: list[SyllabusModuleOut] = Field(default_factory=list)
    learners: list[CourseLearnerOut] = Field(default_factory=list)
    demo: CourseDemoOut
    demoJoiners: list[DemoJoinerOut] = Field(default_factory=list)
    lastMeetSyncAt: datetime | None = None


class CourseListResponse(OkResponse):
    courses: list[CourseOut]


class CourseDetailResponse(OkResponse):
    course: CourseOut


class CourseDeletedResponse(OkResponse):
    removedId: str


class BatchResponse(OkResponse):
    batch: CourseBatchOut


class SyllabusResponse(OkResponse):
    modules: list[SyllabusModuleOut]


class AssetResponse(OkResponse):
    asset: CourseAssetOut


class AssetDeletedResponse(OkResponse):
    removedId: str


class DemoResponse(OkResponse):
    demo: CourseDemoOut


class DemoJoinerResponse(OkResponse):
    joiner: DemoJoinerOut


class LearnerResponse(OkResponse):
    learner: CourseLearnerOut
