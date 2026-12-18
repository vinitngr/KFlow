"""Compact text course lookups for the Kipps agent.

Read-only and live-courses-only: the agent must never quote a Draft course.
Batch seat counts are computed from enrollments so "is there a seat left?" is
answered from real data, not a stored counter. Meet URLs and files are never
rendered here; access is gated through enrollment tools.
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
    ToolGetCourseResponse,
    ToolSearchCoursesRequest,
    ToolSearchCoursesResponse,
)
from kflow_api.services.course_serializers import batch_enrollment_counts, demo_out

_WEEKDAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
_SECTION_TITLES = {
    "overview": "Overview",
    "batches": "Batches",
    "syllabus": "Syllabus",
    "demo": "Demo class",
}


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


def _days_label(days: list[int] | None) -> str:
    labels = [_WEEKDAYS[int(day)] for day in (days or []) if 0 <= int(day) <= 6]
    return ", ".join(labels) if labels else "days TBD"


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


def _seats_label(left: int | None, total: int | None) -> str:
    if left is None or total is None:
        return "no open capped batch"
    return f"{left}/{total} seats left"


def _next_start_label(start: date | None) -> str:
    return start.isoformat() if start else "not scheduled"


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


def _search_block(db: Session, course: Course) -> str:
    counts = batch_enrollment_counts(db, course.id)
    left, total, open_batches = _seats(course, counts)
    next_start = _next_start(open_batches)
    duration = f"{course.duration_weeks} weeks" if course.duration_weeks else "duration not set"
    lines = [
        f"{course.id} — {course.title}",
        (
            f"Mode: {course.mode} | Level: {course.level or 'all levels'} | "
            f"Price: ₹{course.price} | Duration: {duration} | "
            f"Seats: {_seats_label(left, total)} | Next batch: {_next_start_label(next_start)}"
        ),
    ]
    if course.demo_enabled:
        lines.append("Free demo available: yes")
    description = _short(course.description)
    if description:
        lines.append(description)
    return "\n".join(lines)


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
            result = f'No live courses match "{query}". Offer to add the request to the waitlist.'
        else:
            result = "No live courses are available right now. Offer to add the request to the waitlist."
        return ToolSearchCoursesResponse(result=result)

    result = "\n\n".join(_search_block(db, course) for course in matches)
    return ToolSearchCoursesResponse(result=result)


def _overview_lines(course: Course, counts: dict[str, int]) -> list[str]:
    left, total, open_batches = _seats(course, counts)
    next_start = _next_start(open_batches)
    duration = f"{course.duration_weeks} weeks" if course.duration_weeks else "duration not set"
    lines = [
        f"{course.id} — {course.title}",
        (
            f"Mode: {course.mode} | Level: {course.level or 'all levels'} | "
            f"Price: ₹{course.price} | Duration: {duration}"
        ),
        f"Seats: {_seats_label(left, total)} | Next batch: {_next_start_label(next_start)}",
    ]
    if course.demo_enabled:
        lines.append("Free demo available: yes")
    description = _short(course.description)
    if description:
        lines.append(description)
    return lines


def _batch_lines(course: Course, counts: dict[str, int], open_batches: list[CourseBatch]) -> list[str]:
    next_start = _next_start(open_batches)
    lines = [f"Next batch: {_next_start_label(next_start)}"]
    batches = sorted(
        course.batches,
        key=lambda batch: (batch.start_date or date.max, batch.id),
    )
    if not batches:
        lines.append("No batches scheduled yet.")
        return lines
    for batch in batches:
        seats = (
            f"{max(batch.capacity - counts.get(batch.id, 0), 0)}/{batch.capacity} seats left"
            if batch.capacity > 0
            else "no cap"
        )
        dates = (
            f"{(batch.start_date or 'TBD')} to {(batch.end_date or 'TBD')}"
        )
        timing = (
            f"{_days_label(batch.days)} at {batch.start_time or 'TBD'}"
            f" ({batch.duration_minutes} min, {batch.timezone or 'timezone TBD'})"
        )
        lines.append(
            f"- {batch.name} ({batch.status}) | Batch ID: {batch.id} | "
            f"{dates} | {timing} | {seats}"
        )
    return lines


def _syllabus_lines(course: Course) -> list[str]:
    modules = sorted(course.syllabus, key=lambda module: (module.order, module.created_at, module.id))
    if not modules:
        return ["No syllabus published yet."]
    lines: list[str] = []
    for index, module in enumerate(modules, start=1):
        summary = _short(module.summary)
        line = f"{index}. {module.title}"
        if summary:
            line += f" — {summary}"
        lines.append(line)
    return lines


def _demo_lines(course: Course, demo: CourseDemoOut) -> list[str]:
    if not demo.enabled:
        return ["No demo class is available for this course."]
    lines = ["Demo class: available"]
    if demo.capacity > 0:
        left = max(demo.capacity - demo.assigned, 0)
        lines.append(f"Capacity: {demo.capacity} | Seats left: {left}/{demo.capacity}")
    else:
        lines.append("Capacity: no cap")
    if demo.nextSession:
        lines.append(f"Next demo: {demo.nextSession.isoformat()}")
    return lines


def get_course_result(db: Session, course: Course, section: str) -> ToolGetCourseResponse:
    counts = batch_enrollment_counts(db, course.id)
    _, _, open_batches = _seats(course, counts)
    demo = demo_out(course, list(course.demo_joiners))
    blocks = {
        "overview": _overview_lines(course, counts),
        "batches": _batch_lines(course, counts, open_batches),
        "syllabus": _syllabus_lines(course),
        "demo": _demo_lines(course, demo),
    }
    if section == "all":
        rendered = "\n\n".join(
            f"{_SECTION_TITLES[name]}:\n" + "\n".join(lines)
            for name, lines in blocks.items()
        )
        return ToolGetCourseResponse(result=rendered)
    return ToolGetCourseResponse(result="\n".join(blocks[section]))
