"""Course lookups for the Kipps agent.

Read-only and live-courses-only: the agent must never quote a Draft course.
Batch seat counts are computed from enrollments so "is there a seat left?" is
answered from real data, not a stored counter.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import Course, CourseBatch

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.tool_courses import (
    ToolBatchOut,
    ToolCourseDetailResponse,
    ToolCourseListResponse,
    ToolCourseOut,
    ToolCourseSummaryOut,
)
from kflow_api.services.course_serializers import (
    asset_out,
    batch_enrollment_counts,
    demo_out,
    module_out,
)


def list_live_courses(db: Session) -> list[Course]:
    return list(
        db.scalars(
            select(Course)
            .where(Course.status == "Live")
            .order_by(Course.created_at.desc(), Course.id)
        )
    )


def live_course_or_404(db: Session, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None or course.status != "Live":
        raise ApiError(404, "NOT_FOUND", f"No live course with id {course_id}")
    return course


def _batch_out(batch: CourseBatch, enrolled: int) -> ToolBatchOut:
    seats_left = max(batch.capacity - enrolled, 0) if batch.capacity else None
    return ToolBatchOut(
        id=batch.id,
        name=batch.name,
        status=batch.status,
        capacity=batch.capacity,
        enrolled=enrolled,
        seatsLeft=seats_left,
        startDate=batch.start_date,
        endDate=batch.end_date,
        days=list(batch.days or []),
        startTime=batch.start_time,
        durationMinutes=batch.duration_minutes,
        timezone=batch.timezone,
        meetUrl=batch.meet_url,
    )


def tool_course_summary_out(db: Session, course: Course) -> ToolCourseSummaryOut:
    counts = batch_enrollment_counts(db, course.id)
    open_batches = [b for b in course.batches if b.status == "enrolling"]
    capped = [b for b in open_batches if b.capacity > 0]
    seats_left = (
        max(sum(max(b.capacity - counts.get(b.id, 0), 0) for b in capped), 0) if capped else None
    )
    starts = sorted(b.start_date for b in open_batches if b.start_date)
    return ToolCourseSummaryOut(
        id=course.id,
        title=course.title,
        category=course.category,
        mode=course.mode,
        level=course.level,
        language=course.language,
        instructor=course.instructor,
        price=course.price,
        currency="INR",
        durationWeeks=course.duration_weeks,
        seatsLeft=seats_left,
        nextStart=starts[0] if starts else None,
    )


def tool_course_out(db: Session, course: Course) -> ToolCourseOut:
    counts = batch_enrollment_counts(db, course.id)
    batches = sorted(course.batches, key=lambda batch: (batch.created_at, batch.id))
    modules = sorted(course.syllabus, key=lambda module: (module.order, module.created_at))
    files = sorted(course.assets, key=lambda asset: (asset.created_at, asset.id))
    joiners = list(course.demo_joiners)

    return ToolCourseOut(
        id=course.id,
        title=course.title,
        category=course.category,
        mode=course.mode,
        level=course.level,
        language=course.language,
        instructor=course.instructor,
        description=course.description,
        tags=list(course.tags or []),
        price=course.price,
        durationWeeks=course.duration_weeks,
        status=course.status,
        batches=[_batch_out(batch, counts.get(batch.id, 0)) for batch in batches],
        demo=demo_out(course, joiners),
        syllabus=[module_out(module) for module in modules],
        files=[asset_out(asset) for asset in files],
    )


def tool_course_list_out(db: Session) -> ToolCourseListResponse:
    return ToolCourseListResponse(
        courses=[tool_course_summary_out(db, course) for course in list_live_courses(db)]
    )


def tool_course_detail_out(db: Session, course: Course) -> ToolCourseDetailResponse:
    return ToolCourseDetailResponse(course=tool_course_out(db, course))
