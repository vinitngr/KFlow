"""Course serializers and id generation.

Everything the course domain exposes on the wire is assembled here, so the
route handlers stay thin and the shape lives in one place. Wire JSON is
camelCase; DB columns stay snake_case.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import (
    Attendance,
    Contact,
    Course,
    CourseAsset,
    CourseBatch,
    CourseSyllabus,
    DemoJoiner,
    Enrollment,
)

from kflow_api.schemas.course_outputs import (
    CourseAssetOut,
    CourseBatchOut,
    CourseDemoOut,
    CourseDetailResponse,
    CourseDropOut,
    CourseHolidayOut,
    CourseLearnerOut,
    CourseOut,
    CourseScheduleOut,
    DemoAttendanceOut,
    DemoJoinerOut,
    SyllabusModuleOut,
)

_COURSE_ID_RE = re.compile(r"^CRS-(\d+)$")
_BATCH_SUFFIX_RE = re.compile(r"-B(\d+)$")

# Joiner states that occupy a demo seat.
_DEMO_SEAT_STATES = ("pending", "approved")
# Enrollment states that still count as "on the course" for list aggregates.
_ACTIVE_ENROLLMENT_STATES = ("active", "stalled", "completed")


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
# Serializers
# ---------------------------------------------------------------------------


def schedule_out(batch: CourseBatch) -> CourseScheduleOut:
    holidays = [
        CourseHolidayOut(date=item["date"], label=item.get("label") or "")
        for item in (batch.holidays or [])
        if isinstance(item, dict) and item.get("date")
    ]
    return CourseScheduleOut(
        startDate=batch.start_date,
        endDate=batch.end_date,
        days=list(batch.days or []),
        startTime=batch.start_time,
        durationMinutes=batch.duration_minutes,
        timezone=batch.timezone,
        meetUrl=batch.meet_url,
        holidays=holidays,
    )


def batch_out(batch: CourseBatch) -> CourseBatchOut:
    return CourseBatchOut(
        id=batch.id,
        name=batch.name,
        schedule=schedule_out(batch),
        capacity=batch.capacity,
        mentor=batch.mentor,
        status=batch.status,
    )


def module_out(module: CourseSyllabus) -> SyllabusModuleOut:
    return SyllabusModuleOut(
        id=module.id,
        order=module.order,
        title=module.title,
        summary=module.summary,
        topics=list(module.topics or []),
        sessions=module.sessions,
        status=module.status,
    )


def asset_out(asset: CourseAsset) -> CourseAssetOut:
    extra = asset.extra or {}
    return CourseAssetOut(
        id=asset.id,
        name=asset.name,
        kind=asset.kind,
        size=asset.size,
        chunks=int(extra.get("chunks") or 0),
        status=str(extra.get("status") or "pending"),
    )


def demo_joiner_out(joiner: DemoJoiner) -> DemoJoinerOut:
    history = [
        DemoAttendanceOut(date=item["date"], attended=bool(item.get("attended")))
        for item in (joiner.history or [])
        if isinstance(item, dict) and item.get("date")
    ]
    return DemoJoinerOut(
        id=joiner.id,
        name=joiner.name,
        phone=joiner.phone,
        email=joiner.email,
        requestedAt=joiner.requested_at,
        source=joiner.source,
        note=joiner.note,
        assignedSeat=joiner.assigned_seat,
        preferredBatchId=joiner.preferred_batch_id,
        history=history,
        status=joiner.status,
    )


def demo_out(course: Course, joiners: list[DemoJoiner]) -> CourseDemoOut:
    assigned = sum(1 for joiner in joiners if joiner.status in _DEMO_SEAT_STATES)
    return CourseDemoOut(
        enabled=course.demo_enabled,
        maxPerLearner=course.demo_max_per_learner,
        capacity=course.demo_capacity,
        meetUrl=course.demo_meet_url,
        nextSession=course.demo_next_session,
        assigned=assigned,
    )


def learner_out(
    enrollment: Enrollment,
    contact: Contact,
    attendance: dict[str, str],
) -> CourseLearnerOut:
    return CourseLearnerOut(
        id=enrollment.id,
        name=contact.name,
        email=contact.email,
        phone=contact.phone,
        enrolledAt=enrollment.enrolled_at.date(),
        progress=enrollment.progress,
        currentModule=enrollment.current_module,
        lastActiveAt=enrollment.last_active_at.date() if enrollment.last_active_at else None,
        status=enrollment.status,
        source=enrollment.source,
        batchId=enrollment.batch_id,
        attendance=attendance,
    )


def attendance_map(db: Session, enrollment_ids: list[str]) -> dict[str, dict[str, str]]:
    """One query for the whole course: enrollment id → {YYYY-MM-DD: mark}."""
    result: dict[str, dict[str, str]] = {enrollment_id: {} for enrollment_id in enrollment_ids}
    if not enrollment_ids:
        return result
    rows = db.execute(
        select(Attendance.enrollment_id, Attendance.date, Attendance.mark).where(
            Attendance.enrollment_id.in_(enrollment_ids)
        )
    ).all()
    for enrollment_id, day, mark in rows:
        result[enrollment_id][day.isoformat()] = mark
    return result


def _course_enrollments(db: Session, course_id: str) -> list[Enrollment]:
    return list(
        db.scalars(
            select(Enrollment)
            .where(Enrollment.course_id == course_id)
            .order_by(Enrollment.enrolled_at, Enrollment.id)
        )
    )


def course_out(db: Session, course: Course, *, include_learners: bool = True) -> CourseOut:
    """Assemble the full dashboard Course object.

    List views pass `include_learners=False` to skip the per-contact join while
    keeping the aggregate counts correct."""
    enrollments = _course_enrollments(db, course.id)
    enrolled = sum(1 for item in enrollments if item.status in _ACTIVE_ENROLLMENT_STATES)
    progress = round(sum(item.progress for item in enrollments) / len(enrollments)) if enrollments else 0
    completed = sum(1 for item in enrollments if item.status == "completed")
    stalled = sum(1 for item in enrollments if item.status == "stalled")

    learners: list[CourseLearnerOut] = []
    if include_learners and enrollments:
        attendance = attendance_map(db, [item.id for item in enrollments])
        contacts = {
            contact.id: contact
            for contact in db.scalars(
                select(Contact).where(Contact.id.in_({item.contact_id for item in enrollments}))
            )
        }
        for enrollment in enrollments:
            contact = contacts.get(enrollment.contact_id)
            if contact is None:
                continue
            learners.append(learner_out(enrollment, contact, attendance.get(enrollment.id, {})))

    modules = sorted(course.syllabus, key=lambda module: (module.order, module.created_at))
    joiners = sorted(course.demo_joiners, key=lambda joiner: joiner.requested_at, reverse=True)
    batches = sorted(course.batches, key=lambda batch: (batch.created_at, batch.id))
    files = sorted(course.assets, key=lambda asset: (asset.created_at, asset.id))

    return CourseOut(
        id=course.id,
        title=course.title,
        cat=course.category,
        mode=course.mode,
        price=course.price,
        status=course.status,
        enrolled=enrolled,
        prog=progress,
        comp=completed,
        # No ratings or drop-off analytics tables yet; keep the wire shape
        # stable with neutral values until those features land.
        rating=0.0,
        modules=len(modules),
        drop=CourseDropOut(m=-1, name=""),
        dist=[],
        stalled=stalled,
        demand=course.demand_id,
        files=[asset_out(asset) for asset in files],
        description=course.description,
        level=course.level,
        language=course.language,
        tags=list(course.tags or []),
        instructor=course.instructor,
        durationWeeks=course.duration_weeks,
        seats=course.seats,
        batches=[batch_out(batch) for batch in batches],
        syllabus=[module_out(module) for module in modules],
        learners=learners,
        demo=demo_out(course, joiners),
        demoJoiners=[demo_joiner_out(joiner) for joiner in joiners],
        lastMeetSyncAt=course.last_meet_sync_at,
    )


def course_detail_out(db: Session, course: Course) -> CourseDetailResponse:
    return CourseDetailResponse(course=course_out(db, course))
