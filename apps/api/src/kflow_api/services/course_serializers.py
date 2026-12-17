"""Course response serializers.

Wire JSON is camelCase; DB columns stay snake_case and only this module (plus
the services) sees them. Aggregates that need queries (enrollment counts,
attendance maps) are computed here so routes stay thin.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kflow_core import STALLED_AFTER_DAYS, UNPAID_ORDER_STATUSES
from kflow_db import (
    Attendance,
    Contact,
    Course,
    CourseAsset,
    CourseBatch,
    CourseSyllabus,
    DemoJoiner,
    Enrollment,
    Order,
)

from kflow_api.plugins.errors import ApiError
from kflow_api.services.batch_calendar import held_session_dates, scheduled_session_dates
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

# Joiner states that occupy a demo seat.
_DEMO_SEAT_STATES = ("pending", "approved")
# Enrollment states that still count as "on the course" for list aggregates.
_ACTIVE_ENROLLMENT_STATES = ("active", "stalled", "completed")


def _batch_progress_percent(batch: CourseBatch, now: datetime) -> int | None:
    """Percent of the batch's scheduled sessions already delivered.

    Progress follows the batch lifecycle: a draft/enrolling batch has not
    started (0%), a paused batch is frozen at `paused_at`, and a completed
    batch is 100% regardless of the calendar. Only an active batch advances
    with time, counting sessions whose start time has passed (weekly off days
    and holidays excluded).
    """
    if batch.status == "completed":
        return 100
    if batch.status in ("draft", "enrolling"):
        return 0

    total = len(scheduled_session_dates(batch))
    if total == 0:
        return None

    reference = now
    if batch.status == "paused" and batch.paused_at is not None:
        paused = batch.paused_at
        reference = paused.replace(tzinfo=timezone.utc) if paused.tzinfo is None else paused
    passed = len(held_session_dates(batch, reference))
    return round((passed / total) * 100)


def _course_progress_percent(enrollments: list[Enrollment]) -> int:
    """Average learner progress (0–100) across non-dropped enrollments."""
    values = [
        item.progress for item in enrollments if item.status in _ACTIVE_ENROLLMENT_STATES
    ]
    if not values:
        return 0
    return round(sum(values) / len(values))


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


def batch_out(
    batch: CourseBatch, enrolled: int = 0, now: datetime | None = None
) -> CourseBatchOut:
    return CourseBatchOut(
        id=batch.id,
        name=batch.name,
        schedule=schedule_out(batch),
        capacity=batch.capacity,
        enrolled=enrolled,
        mentor=batch.mentor,
        status=batch.status,
        progress=_batch_progress_percent(batch, now or datetime.now().astimezone()),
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
        description=asset.description,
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


def _payment_status(order: Order | None) -> str:
    if order is None:
        return "none"
    if order.status == "paid":
        return "paid"
    if order.status in UNPAID_ORDER_STATUSES:
        return "unpaid"
    return "none"


def _latest_orders(db: Session, course_id: str, contact_ids: set[str]) -> dict[str, Order]:
    """Latest order per contact for one course (one query for the roster)."""
    if not contact_ids:
        return {}
    latest: dict[str, Order] = {}
    rows = db.scalars(
        select(Order)
        .where(Order.course_id == course_id, Order.contact_id.in_(contact_ids))
        .order_by(Order.created_at.desc(), Order.id)
    )
    for order in rows:
        latest.setdefault(order.contact_id, order)
    return latest


def _latest_order_for_enrollment(db: Session, enrollment: Enrollment) -> Order | None:
    return db.scalar(
        select(Order)
        .where(
            Order.contact_id == enrollment.contact_id,
            Order.course_id == enrollment.course_id,
        )
        .order_by(Order.created_at.desc(), Order.id)
        .limit(1)
    )


def learner_out(
    enrollment: Enrollment,
    contact: Contact,
    attendance: dict[str, str],
    order: Order | None = None,
) -> CourseLearnerOut:
    status = enrollment.status
    if (
        status == "active"
        and enrollment.last_active_at is not None
        and (datetime.now().astimezone().date() - enrollment.last_active_at.date()).days
        > STALLED_AFTER_DAYS
    ):
        # Time keeps moving even when attendance isn't marked; a learner with
        # no attended session in over a week reads as stalled immediately.
        status = "stalled"
    return CourseLearnerOut(
        id=enrollment.id,
        name=contact.name,
        email=contact.email,
        phone=contact.phone,
        enrolledAt=enrollment.enrolled_at.date(),
        progress=enrollment.progress,
        currentModule=enrollment.current_module,
        lastActiveAt=enrollment.last_active_at.date() if enrollment.last_active_at else None,
        status=status,
        source=enrollment.source,
        paymentStatus=_payment_status(order),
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


def batch_enrollment_counts(db: Session, course_id: str) -> dict[str, int]:
    """Learners per batch, used for capacity questions from the agent."""
    rows = db.execute(
        select(Enrollment.batch_id, func.count())
        .where(
            Enrollment.course_id == course_id,
            Enrollment.status.in_(_ACTIVE_ENROLLMENT_STATES),
            Enrollment.batch_id.is_not(None),
        )
        .group_by(Enrollment.batch_id)
    ).all()
    return {batch_id: count for batch_id, count in rows if batch_id}


def course_out(db: Session, course: Course, *, include_learners: bool = True) -> CourseOut:
    """Assemble the full dashboard Course object.

    List views pass `include_learners=False` to skip the per-contact join while
    keeping the aggregate counts correct."""
    enrollments = _course_enrollments(db, course.id)
    enrolled = sum(1 for item in enrollments if item.status in _ACTIVE_ENROLLMENT_STATES)
    progress = _course_progress_percent(enrollments)
    completed = sum(1 for item in enrollments if item.status == "completed")
    stalled = sum(1 for item in enrollments if item.status == "stalled")

    learners: list[CourseLearnerOut] = []
    if include_learners and enrollments:
        attendance = attendance_map(db, [item.id for item in enrollments])
        contact_ids = {item.contact_id for item in enrollments}
        contacts = {
            contact.id: contact
            for contact in db.scalars(select(Contact).where(Contact.id.in_(contact_ids)))
        }
        orders = _latest_orders(db, course.id, contact_ids)
        for enrollment in enrollments:
            contact = contacts.get(enrollment.contact_id)
            if contact is None:
                continue
            learners.append(
                learner_out(
                    enrollment,
                    contact,
                    attendance.get(enrollment.id, {}),
                    orders.get(enrollment.contact_id),
                )
            )

    modules = sorted(course.syllabus, key=lambda module: (module.order, module.created_at))
    joiners = sorted(course.demo_joiners, key=lambda joiner: joiner.requested_at, reverse=True)
    batches = sorted(course.batches, key=lambda batch: (batch.created_at, batch.id))
    files = sorted(course.assets, key=lambda asset: (asset.created_at, asset.id))
    batch_counts = batch_enrollment_counts(db, course.id)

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
        bannerUrl=course.banner_url,
        description=course.description,
        level=course.level,
        language=course.language,
        tags=list(course.tags or []),
        instructor=course.instructor,
        durationWeeks=course.duration_weeks,
        seats=course.seats,
        batches=[
            batch_out(batch, batch_counts.get(batch.id, 0)) for batch in batches
        ],
        syllabus=[module_out(module) for module in modules],
        learners=learners,
        demo=demo_out(course, joiners),
        demoJoiners=[demo_joiner_out(joiner) for joiner in joiners],
        lastMeetSyncAt=course.last_meet_sync_at,
    )


def course_detail_out(db: Session, course: Course) -> CourseDetailResponse:
    return CourseDetailResponse(course=course_out(db, course))


def learner_detail(db: Session, enrollment: Enrollment) -> CourseLearnerOut:
    """One learner, with the contact row and attendance map already joined."""
    contact = db.get(Contact, enrollment.contact_id)
    if contact is None:
        # The FK guarantees a contact; this is a defensive 404, not a rule.
        raise ApiError(404, "NOT_FOUND", "The learner's contact is missing")
    attendance = attendance_map(db, [enrollment.id])[enrollment.id]
    return learner_out(
        enrollment,
        contact,
        attendance,
        _latest_order_for_enrollment(db, enrollment),
    )
