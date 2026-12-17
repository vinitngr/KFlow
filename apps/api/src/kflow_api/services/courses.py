"""Course queries, id generation, and course/batch mutations.

Read shapes live in `services/course_serializers.py`; this module owns writes
and lookups so route handlers only parse, delegate, and return.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import Course, CourseAsset, CourseBatch, CourseSyllabus, Enrollment, Order
from kflow_db.base import utcnow

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import (
    BatchPatchRequest,
    CourseBatchInput,
    CourseCreateRequest,
    CourseDemoInput,
    CourseHolidayInput,
    CoursePatchRequest,
    CourseScheduleInput,
)

_COURSE_ID_RE = re.compile(r"^CRS-(\d+)$")
_BATCH_SUFFIX_RE = re.compile(r"-B(\d+)$")


# ---------------------------------------------------------------------------
# Id generation
# ---------------------------------------------------------------------------


def next_course_id(db: Session) -> str:
    """`CRS-01`, `CRS-02`, … — readable ids the dashboard and agent share."""
    highest = 0
    for value in db.scalars(select(Course.id)):
        match = _COURSE_ID_RE.match(value)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"CRS-{highest + 1:02d}"


def next_batch_id(db: Session, course_id: str) -> str:
    """`<courseId>-B1`, `-B2`, … scoped to one course."""
    highest = 0
    for value in db.scalars(select(CourseBatch.id).where(CourseBatch.course_id == course_id)):
        match = _BATCH_SUFFIX_RE.search(value)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"{course_id}-B{highest + 1}"


# ---------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------


def list_courses(db: Session) -> list[Course]:
    return list(db.scalars(select(Course).order_by(Course.created_at.desc(), Course.id)))


def course_or_404(db: Session, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise ApiError(404, "NOT_FOUND", f"No course with id {course_id}")
    return course


def batch_or_404(db: Session, course_id: str, batch_id: str) -> CourseBatch:
    batch = db.get(CourseBatch, batch_id)
    if batch is None or batch.course_id != course_id:
        raise ApiError(404, "NOT_FOUND", f"No batch {batch_id} on course {course_id}")
    return batch


# ---------------------------------------------------------------------------
# Schedule + demo mapping (wire → columns)
# ---------------------------------------------------------------------------


def apply_schedule(batch: CourseBatch, schedule: CourseScheduleInput) -> None:
    batch.start_date = schedule.startDate
    batch.end_date = schedule.endDate
    batch.days = list(schedule.days)
    batch.start_time = schedule.startTime
    batch.duration_minutes = schedule.durationMinutes
    batch.timezone = schedule.timezone
    batch.meet_url = schedule.meetUrl
    batch.holidays = [
        {"date": holiday.date.isoformat(), "label": holiday.label}
        for holiday in schedule.holidays
    ]


def apply_demo_input(course: Course, demo: CourseDemoInput) -> None:
    course.demo_enabled = demo.enabled
    course.demo_max_per_learner = demo.maxPerLearner
    course.demo_capacity = demo.capacity
    course.demo_meet_url = demo.meetUrl
    course.demo_next_session = demo.nextSession


# ---------------------------------------------------------------------------
# Mutations
# ---------------------------------------------------------------------------


def create_course(db: Session, payload: CourseCreateRequest) -> Course:
    """Create the course aggregate in one transaction.

    Batches get readable ids in payload order, syllabus modules get 0…n order,
    and demo policy is stored on the course so the agent can quote it."""
    course = Course(
        id=next_course_id(db),
        title=payload.title.strip(),
        category=payload.category.strip(),
        mode=payload.mode.strip(),
        level=payload.level,
        language=payload.language,
        instructor=payload.instructor,
        description=payload.description,
        tags=[tag.strip() for tag in payload.tags if tag.strip()],
        price=payload.price,
        seats=payload.seats,
        duration_weeks=payload.durationWeeks,
        status="Live" if payload.publish else "Draft",
        demand_id=payload.demandId,
    )
    if payload.demo is not None:
        apply_demo_input(course, payload.demo)
    db.add(course)
    db.flush()

    for spec in payload.batches:
        add_batch(db, course.id, spec, commit=False)
    for index, module in enumerate(payload.syllabus):
        db.add(
            CourseSyllabus(
                course_id=course.id,
                order=index,
                title=module.title.strip(),
                summary=module.summary,
                topics=list(module.topics),
                sessions=module.sessions,
                status=module.status,
            )
        )
    for asset in payload.assets:
        db.add(
            CourseAsset(
                course_id=course.id,
                name=asset.name.strip(),
                kind=asset.kind.strip(),
                description=asset.description,
                size=asset.size,
                url=asset.url,
            )
        )

    from kflow_api.services import demand as demand_service

    demand_service.link_demand_to_course(db, course)
    db.commit()
    db.refresh(course)
    return course


def publish_course(db: Session, course: Course) -> Course:
    """Draft → Live. Publishing twice is a no-op for the course, while the
    linked demand topic is reconciled either way."""
    if course.status != "Live":
        course.status = "Live"
    from kflow_api.services import demand as demand_service

    demand_service.sync_demand_for_course(db, course)
    db.commit()
    db.refresh(course)
    return course


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def patch_course(db: Session, course: Course, payload: CoursePatchRequest) -> Course:
    """Apply only the fields the caller actually sent."""
    sent = payload.model_fields_set
    if payload.title is not None:
        course.title = payload.title.strip()
        from kflow_api.services import tags as tag_service

        tag_service.sync_course_tag_name(db, course)
    if payload.category is not None:
        course.category = payload.category.strip()
    if payload.mode is not None:
        course.mode = payload.mode.strip()
    if "level" in sent:
        course.level = _clean_optional(payload.level)
    if "language" in sent:
        course.language = _clean_optional(payload.language)
    if "instructor" in sent:
        course.instructor = _clean_optional(payload.instructor)
    if "description" in sent:
        course.description = _clean_optional(payload.description)
    if payload.tags is not None:
        course.tags = [tag.strip() for tag in payload.tags if tag.strip()]
    if payload.price is not None:
        course.price = payload.price
    if payload.seats is not None:
        course.seats = payload.seats
    if payload.durationWeeks is not None:
        course.duration_weeks = payload.durationWeeks
    db.commit()
    db.refresh(course)
    return course


def set_banner(db: Session, course: Course, data: bytes, content_type: str) -> Course:
    """Store banner bytes on the course; the public URL is derived from the id."""
    course.banner_data = data
    course.banner_mime = content_type
    course.banner_url = f"/api/courses/{course.id}/banner"
    db.commit()
    db.refresh(course)
    return course


def clear_banner(db: Session, course: Course) -> Course:
    """Remove a banner; clearing an already-empty banner is a no-op."""
    if course.banner_data is not None or course.banner_url is not None or course.banner_mime is not None:
        course.banner_data = None
        course.banner_mime = None
        course.banner_url = None
        db.commit()
        db.refresh(course)
    return course


def delete_course(db: Session, course: Course, *, config=None) -> str:
    """Delete a course and everything that hangs off it.

    Batches, syllabus, assets, demo joiners, enrollments and their attendance
    cascade with the row. Contacts survive: a person is workspace data, not
    course data, and may be enrolled elsewhere."""
    from kflow_api.services import tags

    course_id = course.id
    rows = list(
        db.execute(
            select(Enrollment.id, Enrollment.contact_id).where(
                Enrollment.course_id == course_id
            )
        ).all()
    )
    order_rows = list(
        db.execute(
            select(Order.id, Order.contact_id).where(Order.course_id == course_id)
        ).all()
    )
    for enrollment_id, _contact_id in rows:
        tags.remove_assignment(db, source_type="enrollment", source_id=enrollment_id)
    for order_id, _contact_id in order_rows:
        tags.remove_assignment(db, source_type="order", source_id=order_id)
    course_tag = tags.enrollment_tag_for_course(db, course_id)
    unpaid_tag = tags.unpaid_tag_for_course(db, course_id)
    batch_tags = [
        tag
        for batch in course.batches
        if (tag := tags.enrollment_batch_tag_for_batch(db, batch.id)) is not None
    ]
    tag_ids = list(
        dict.fromkeys(
            [tag.id for tag in ([course_tag] if course_tag is not None else []) + ([unpaid_tag] if unpaid_tag is not None else []) + batch_tags]
        )
    )
    contact_ids = list(
        dict.fromkeys(
            [contact_id for _, contact_id in rows]
            + [contact_id for _, contact_id in order_rows]
        )
    )
    from kflow_api.services import demand as demand_service

    demand_service.unlink_demand_from_course(db, course)
    db.delete(course)
    db.commit()
    from kflow_api.services.tag_sync import delete_tag, push_contact_tags

    if config is not None:
        for contact_id in contact_ids:
            push_contact_tags(db, config, contact_id)
    # Push first while the tags are still mapped so contact PATCHes can strip
    # them, then remove the now-orphaned course/batch tags (and Kipps mirrors).
    for tag_id in tag_ids:
        delete_tag(db, config, tag_id=tag_id)
    return course_id


def add_batch(
    db: Session,
    course_id: str,
    payload: CourseBatchInput,
    *,
    commit: bool = True,
) -> CourseBatch:
    batch = CourseBatch(
        id=next_batch_id(db, course_id),
        course_id=course_id,
        name=payload.name.strip(),
        capacity=payload.capacity,
        mentor=payload.mentor,
        status="enrolling",
    )
    apply_schedule(batch, payload.schedule)
    db.add(batch)
    if commit:
        db.commit()
        db.refresh(batch)
    else:
        db.flush()
    return batch


def patch_batch(db: Session, batch: CourseBatch, payload: BatchPatchRequest) -> CourseBatch:
    """Apply only the fields the caller actually sent."""
    sent = payload.model_fields_set
    if payload.name is not None:
        batch.name = payload.name.strip()
        from kflow_api.services import tags as tag_service

        tag_service.sync_batch_tag_name(db, batch)
    if payload.capacity is not None:
        batch.capacity = payload.capacity
    if "mentor" in sent:
        batch.mentor = payload.mentor
    if payload.status is not None:
        was_paused = batch.status == "paused"
        batch.status = payload.status
        if payload.status == "paused" and not was_paused:
            batch.paused_at = utcnow()
        elif payload.status != "paused":
            batch.paused_at = None
    if payload.schedule is not None:
        apply_schedule(batch, payload.schedule)
    db.commit()
    db.refresh(batch)
    return batch


def add_holiday(db: Session, batch: CourseBatch, payload: CourseHolidayInput) -> CourseBatch:
    day = payload.date.isoformat()
    holidays = [item for item in (batch.holidays or []) if isinstance(item, dict)]
    if any(item.get("date") == day for item in holidays):
        raise ApiError(409, "CONFLICT", f"{day} is already a holiday for this batch")
    holidays.append({"date": day, "label": payload.label.strip()})
    holidays.sort(key=lambda item: item.get("date") or "")
    batch.holidays = holidays
    db.commit()
    db.refresh(batch)
    return batch


def remove_holiday(db: Session, batch: CourseBatch, day: str) -> CourseBatch:
    holidays = [item for item in (batch.holidays or []) if isinstance(item, dict)]
    remaining = [item for item in holidays if item.get("date") != day]
    if len(remaining) == len(holidays):
        raise ApiError(404, "NOT_FOUND", f"{day} is not a holiday for this batch")
    batch.holidays = remaining
    db.commit()
    db.refresh(batch)
    return batch
