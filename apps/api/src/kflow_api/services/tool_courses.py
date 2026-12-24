"""Structured course lookups for the Kipps agent.

Read-only and live-courses-only: the agent must never quote a Draft course.
Batch seat counts are computed from enrollments so "is there a seat left?" is
answered from real data, not a stored counter. Meet URLs and files are never
returned here; access is gated through enrollment tools.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_core import topic_tokens
from kflow_db import Course, CourseBatch

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_outputs import CourseDemoOut
from kflow_api.schemas.tool_courses import (
    ToolCourseBatchOut,
    ToolCourseDemoOut,
    ToolCourseSummaryOut,
    ToolCourseSyllabusOut,
    ToolGetCourseResponse,
    ToolSearchCoursesRequest,
    ToolSearchCoursesResponse,
)
from kflow_api.services.course_serializers import batch_enrollment_counts, demo_out


def list_live_courses(db: Session) -> list[Course]:
    return list(
        db.scalars(
            select(Course)
            .where(Course.status == "Live")
            .order_by(Course.created_at.desc(), Course.id)
        )
    )


def live_course_or_404(db: Session, course_id: str) -> Course:
    course = db.get(Course, course_id.strip())
    if course is None or course.status != "Live":
        raise ApiError(404, "NOT_FOUND", f"No live course with id {course_id}")
    return course


def _short(text: str | None, limit: int = 220) -> str:
    cleaned = " ".join((text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"


def _seats(course: Course, counts: dict[str, int]) -> tuple[int | None, int | None, list[CourseBatch]]:
    """Left/total seats across open capped batches; None when no batch has a cap."""
    open_batches = [batch for batch in course.batches if batch.status == "enrolling"]
    capped = [batch for batch in open_batches if batch.capacity > 0]
    if not capped:
        return None, None, open_batches
    total = sum(batch.capacity for batch in capped)
    left = sum(max(batch.capacity - counts.get(batch.id, 0), 0) for batch in capped)
    return left, total, open_batches


def _next_start(open_batches: list[CourseBatch]) -> date | None:
    starts = sorted(batch.start_date for batch in open_batches if batch.start_date is not None)
    return starts[0] if starts else None


def _course_search_score(
    course: Course,
    query_tokens: set[str],
    *,
    level: str | None,
    category: str | None,
) -> float | None:
    score = 0.0
    if query_tokens:
        title_tokens = topic_tokens(course.title)
        body_tokens = topic_tokens(
            " ".join(
                part
                for part in (
                    course.title,
                    course.description or "",
                    course.category,
                    course.level or "",
                    " ".join(str(tag) for tag in (course.tags or [])),
                )
                if part
            )
        )
        hits = len(query_tokens & body_tokens)
        if hits == 0:
            return None
        title_hits = len(query_tokens & title_tokens)
        score = title_hits * 2.0 + hits / len(query_tokens)
    if category and category.strip().lower() == course.category.strip().lower():
        score += 1.0
    if level and course.level and level.strip().lower() == course.level.strip().lower():
        score += 0.75
    return score


def _summary_out(course: Course, counts: dict[str, int]) -> ToolCourseSummaryOut:
    left, total, open_batches = _seats(course, counts)
    return ToolCourseSummaryOut(
        id=course.id,
        title=course.title,
        mode=course.mode,
        level=course.level,
        price=course.price,
        currency="INR",
        durationWeeks=course.duration_weeks,
        seatsLeft=left,
        seatsTotal=total,
        nextBatchStart=_next_start(open_batches),
        demoAvailable=bool(course.demo_enabled),
        description=_short(course.description) or None,
    )


def search_courses(db: Session, payload: ToolSearchCoursesRequest) -> ToolSearchCoursesResponse:
    query = (payload.query or "").strip()
    mode = (payload.mode or "").strip()
    level = (payload.level or "").strip() or None
    category = (payload.category or "").strip() or None
    query_tokens = topic_tokens(query) if query else set()

    ranked: list[tuple[float, Course]] = []
    for course in list_live_courses(db):
        if mode and course.mode.strip().lower() != mode.lower():
            continue
        score = _course_search_score(course, query_tokens, level=level, category=category)
        if score is not None:
            ranked.append((score, course))

    ranked.sort(key=lambda item: item[0], reverse=True)
    matches = [course for _, course in ranked[:5]]
    if not matches:
        if query:
            message = f'No live courses match "{query}". Offer to add the request to the waitlist.'
        else:
            message = "No live courses are available right now. Offer to add the request to the waitlist."
        return ToolSearchCoursesResponse(courses=[], message=message)

    return ToolSearchCoursesResponse(
        courses=[_summary_out(course, batch_enrollment_counts(db, course.id)) for course in matches]
    )


def _batch_out(batch: CourseBatch, enrolled: int) -> ToolCourseBatchOut:
    return ToolCourseBatchOut(
        id=batch.id,
        name=batch.name,
        status=batch.status,
        capacity=batch.capacity,
        enrolled=enrolled,
        seatsLeft=max(batch.capacity - enrolled, 0) if batch.capacity > 0 else None,
        startDate=batch.start_date,
        endDate=batch.end_date,
        days=list(batch.days or []),
        startTime=batch.start_time,
        durationMinutes=batch.duration_minutes,
        timezone=batch.timezone,
    )


def _batches_out(course: Course, counts: dict[str, int]) -> list[ToolCourseBatchOut]:
    batches = sorted(
        course.batches,
        key=lambda batch: (batch.start_date or date.max, batch.id),
    )
    return [_batch_out(batch, counts.get(batch.id, 0)) for batch in batches]


def _syllabus_out(course: Course) -> list[ToolCourseSyllabusOut]:
    modules = sorted(course.syllabus, key=lambda module: (module.order, module.created_at, module.id))
    return [
        ToolCourseSyllabusOut(
            order=module.order,
            title=module.title,
            summary=_short(module.summary) or None,
        )
        for module in modules
    ]


def _demo_out(demo: CourseDemoOut) -> ToolCourseDemoOut:
    if not demo.enabled:
        return ToolCourseDemoOut(enabled=False, capacity=demo.capacity, seatsLeft=None, nextSession=None)
    seats_left = max(demo.capacity - demo.assigned, 0) if demo.capacity > 0 else None
    return ToolCourseDemoOut(
        enabled=True,
        capacity=demo.capacity,
        seatsLeft=seats_left,
        nextSession=demo.nextSession.isoformat() if demo.nextSession else None,
    )


def get_course_result(db: Session, course: Course, section: str) -> ToolGetCourseResponse:
    counts = batch_enrollment_counts(db, course.id)
    _, _, open_batches = _seats(course, counts)
    demo = demo_out(course, list(course.demo_joiners))
    include_overview = section in ("overview", "all")
    include_batches = section in ("batches", "all")
    include_syllabus = section in ("syllabus", "all")
    include_demo = section in ("demo", "all")
    return ToolGetCourseResponse(
        courseId=course.id,
        title=course.title,
        section=section,
        overview=_summary_out(course, counts) if include_overview else None,
        batches=_batches_out(course, counts) if include_batches else None,
        nextBatchStart=_next_start(open_batches) if section in ("overview", "batches", "all") else None,
        syllabus=_syllabus_out(course) if include_syllabus else None,
        demo=_demo_out(demo) if include_demo else None,
    )
