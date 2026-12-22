"""Enrollment, batch assignment, and attendance mutations.

Contacts are reused by phone: one person, one `contacts` row, many enrollments.
Attendance is keyed by enrollment + day, so re-marking a day updates in place.
Every write respects the workspace enrollment/payment policies from Settings.
"""

from __future__ import annotations

from datetime import datetime, time
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kflow_db import (
    Attendance,
    Contact,
    Course,
    CourseBatch,
    CourseSyllabus,
    Enrollment,
    utcnow,
)

from kflow_core import (
    ACTIVE_ENROLLMENT_STATUSES,
    attendance_progress_percent,
    check_batch_enrollable,
    evaluate_enrollment,
    learner_status,
)
from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import AttendanceUpsertRequest, EnrollmentCreateRequest
from kflow_api.services import contacts as contact_service
from kflow_api.services import tags
from kflow_api.services.activity import ActorRef, record_activity
from kflow_api.services.activity_commerce import enrollment_created
from kflow_api.services.batch_calendar import held_session_dates
from kflow_api.services.courses import batch_or_404


def learner_or_404(db: Session, course_id: str, learner_id: str) -> Enrollment:
    enrollment = db.get(Enrollment, learner_id)
    if enrollment is None or enrollment.course_id != course_id:
        raise ApiError(404, "NOT_FOUND", f"No learner {learner_id} on course {course_id}")
    return enrollment


def batch_enrolled_count(db: Session, batch_id: str) -> int:
    """Occupied seats in one batch (dropped enrollments release their seat)."""
    return int(
        db.scalar(
            select(func.count())
            .select_from(Enrollment)
            .where(
                Enrollment.batch_id == batch_id,
                Enrollment.status.in_(ACTIVE_ENROLLMENT_STATUSES),
            )
        )
        or 0
    )


def _auto_batch(db: Session, course: Course) -> CourseBatch | None:
    """First open batch with a free seat, when auto-assign is enabled."""
    for batch in sorted(course.batches, key=lambda item: (item.created_at, item.id)):
        if batch.status != "enrolling":
            continue
        if batch.capacity <= 0 or batch_enrolled_count(db, batch.id) < batch.capacity:
            return batch
    return None


def _resolve_batch(
    db: Session, course: Course, batch_id: str | None, policy: dict
) -> CourseBatch | None:
    if batch_id:
        return batch_or_404(db, course.id, batch_id)
    if policy.get("autoAssignDefaultBatch"):
        return _auto_batch(db, course)
    if policy.get("requireBatch"):
        raise ApiError(409, "CONFLICT", "A batch is required to enroll in this course")
    return None


def enroll_learner(
    db: Session,
    course: Course,
    payload: EnrollmentCreateRequest,
    *,
    policy: dict | None = None,
    config: Settings | None = None,
    actor: ActorRef | None = None,
) -> Enrollment:
    """Enroll a contact, reusing the contact row when the phone already exists."""
    policy = policy or {}
    contact = contact_service.contact_for_phone(
        db,
        name=payload.name.strip(),
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        source=payload.source,
        overwrite_name=False,
    )

    if policy.get("requireEmail") and not contact.email:
        raise ApiError(400, "VALIDATION_ERROR", "This workspace requires an email to enroll")

    active = int(
        db.scalar(
            select(func.count())
            .select_from(Enrollment)
            .where(
                Enrollment.contact_id == contact.id,
                Enrollment.course_id == course.id,
                Enrollment.status.in_(ACTIVE_ENROLLMENT_STATUSES),
            )
        )
        or 0
    )
    if active > 0 and policy.get("oneActiveEnrollmentPerCourse"):
        raise ApiError(409, "CONFLICT", f"{contact.name} is already enrolled in {course.title}")
    if active == 0:
        dropped = int(
            db.scalar(
                select(func.count())
                .select_from(Enrollment)
                .where(
                    Enrollment.contact_id == contact.id,
                    Enrollment.course_id == course.id,
                    Enrollment.status == "dropped",
                )
            )
            or 0
        )
        if dropped > 0 and not policy.get("allowReenrollAfterDrop"):
            raise ApiError(
                409,
                "CONFLICT",
                "Re-enrollment after dropping is disabled for this workspace",
            )

    batch = _resolve_batch(db, course, payload.batchId, policy)
    decision = evaluate_enrollment(
        course_status=course.status,
        batch_status=batch.status if batch else None,
        batch_capacity=batch.capacity if batch else 0,
        enrolled_count=batch_enrolled_count(db, batch.id) if batch else 0,
        require_batch=bool(policy.get("requireBatch", False)),
        require_live_course=bool(policy.get("requireLiveCourse", True)),
        enforce_capacity=bool(policy.get("enforceBatchCapacity", True)),
    )
    if not decision.allowed:
        raise ApiError(409, "CONFLICT", decision.message or "Enrollment is not allowed")

    enrollment = Enrollment(
        contact_id=contact.id,
        course_id=course.id,
        batch_id=batch.id if batch else None,
        status="active",
        source=payload.source,
        enrolled_at=(
            datetime.combine(payload.enrolledAt, time.min) if payload.enrolledAt else utcnow()
        ),
    )
    db.add(enrollment)
    db.flush()
    enrollment_created(db, enrollment, actor)
    tags.on_enrollment_changed(db, enrollment)
    db.commit()
    db.refresh(enrollment)
    from kflow_api.services.tag_sync import push_contact_tags

    push_contact_tags(db, config, contact.id)
    return enrollment


def assign_batch(
    db: Session,
    course: Course,
    enrollment: Enrollment,
    batch_id: str | None,
    *,
    config: Settings | None = None,
    actor: ActorRef | None = None,
) -> Enrollment:
    """Assign, move, or clear (batchId=null) a learner's cohort."""
    old_batch_id = enrollment.batch_id
    batch = None
    if batch_id is not None:
        batch = batch_or_404(db, course.id, batch_id)
        if batch.id != enrollment.batch_id:
            enrolled = batch_enrolled_count(db, batch.id)
            # Moving a learner into a batch must respect the same seat policy
            # as a new enrollment; clearing the batch always frees a seat.
            decision = check_batch_enrollable(batch.status, batch.capacity, enrolled)
            if not decision.allowed:
                raise ApiError(409, "CONFLICT", decision.message or "Batch is full")
    if enrollment.batch_id != batch_id:
        record_activity(db, type="enrollment.batch_assigned", summary="Learner batch changed",
                        actor=actor, subject_type="enrollment", subject_id=enrollment.id,
                        meta={"courseId": course.id, "contactId": enrollment.contact_id,
                              "from": enrollment.batch_id, "to": batch_id})
    enrollment.batch_id = batch_id
    tags.on_enrollment_changed(db, enrollment)
    db.commit()
    db.refresh(enrollment)
    if config is not None:
        from kflow_api.services.tag_sync import push_contact_tags

        push_contact_tags(db, config, enrollment.contact_id)
        if old_batch_id and batch_id and old_batch_id != batch_id and batch and batch.meet_url:
            from kflow_api.services.learner_messages import send_learner_update

            schedule = ", ".join(part for part in (batch.name, batch.start_time, batch.timezone) if part)
            send_learner_update(
                db, config, event="batchSwitchConfirmed", phone=enrollment.contact.phone,
                values=(enrollment.contact.name, course.title, schedule, batch.meet_url),
            )
    return enrollment


def recompute_learner_progress(db: Session, enrollment: Enrollment) -> None:
    """Refresh stored progress/status from the learner's attendance.

    Progress is attended sessions over sessions held so far for the batch;
    status follows the stalled rule (no attended session for 7+ days). Called
    after attendance writes so the dashboard advances without manual edits.
    """
    if enrollment.status in ("dropped", "completed"):
        return
    batch = db.get(CourseBatch, enrollment.batch_id) if enrollment.batch_id else None
    now = datetime.now().astimezone()
    held = held_session_dates(batch, now) if batch is not None else []
    marks = list(
        db.scalars(select(Attendance).where(Attendance.enrollment_id == enrollment.id))
    )
    present_dates = {record.date for record in marks if record.mark == "present"}
    present_held = [day for day in held if day in present_dates]
    progress = attendance_progress_percent(len(present_held), len(held))
    module_count = int(
        db.scalar(
            select(func.count())
            .select_from(CourseSyllabus)
            .where(CourseSyllabus.course_id == enrollment.course_id)
        )
        or 0
    )
    last_present = max(present_dates) if present_dates else None
    batch_started = batch is not None and (
        bool(held) or (batch.start_date is not None and batch.start_date <= now.date())
    )
    enrollment.progress = progress
    enrollment.current_module = (
        0 if progress == 0 or module_count == 0 else max(1, ceil(progress / 100 * module_count))
    )
    enrollment.status = learner_status(last_present, now.date(), batch_started=batch_started)
    if last_present is not None:
        enrollment.last_active_at = datetime.combine(last_present, time(12, 0))


def upsert_attendance(
    db: Session,
    batch: CourseBatch,
    payload: AttendanceUpsertRequest,
    *,
    policy: dict | None = None,
) -> Enrollment:
    """Mark one learner for one day. The mentor marks learners of their batch."""
    policy = policy or {}
    enrollment = learner_or_404(db, batch.course_id, payload.learnerId)
    if enrollment.batch_id != batch.id:
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Assign this learner to the batch before marking attendance",
        )
    if not policy.get("allowClassAccessWithoutPayment", True):
        from kflow_api.services.enrollments import order_for_row

        order = order_for_row(db, enrollment, None)
        if order is not None and order.status != "paid":
            raise ApiError(
                409,
                "CONFLICT",
                "Payment is still pending and class access before payment is disabled",
            )

    record = db.scalar(
        select(Attendance).where(
            Attendance.enrollment_id == enrollment.id,
            Attendance.date == payload.date,
        )
    )
    if record is None:
        db.add(Attendance(enrollment_id=enrollment.id, date=payload.date, mark=payload.mark))
    else:
        record.mark = payload.mark
    db.flush()
    recompute_learner_progress(db, enrollment)
    db.commit()
    db.refresh(enrollment)
    return enrollment
