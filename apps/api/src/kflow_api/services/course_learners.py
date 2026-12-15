"""Enrollment, batch assignment, and attendance mutations.

Contacts are reused by phone: one person, one `contacts` row, many enrollments.
Attendance is keyed by enrollment + day, so re-marking a day updates in place.
"""

from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import Attendance, Contact, Course, CourseBatch, Enrollment, utcnow

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import AttendanceUpsertRequest, EnrollmentCreateRequest
from kflow_api.services.courses import batch_or_404


def learner_or_404(db: Session, course_id: str, learner_id: str) -> Enrollment:
    enrollment = db.get(Enrollment, learner_id)
    if enrollment is None or enrollment.course_id != course_id:
        raise ApiError(404, "NOT_FOUND", f"No learner {learner_id} on course {course_id}")
    return enrollment


def enroll_learner(db: Session, course: Course, payload: EnrollmentCreateRequest) -> Enrollment:
    """Enroll a contact, reusing the contact row when the phone already exists."""
    phone = payload.phone.strip()
    contact = db.scalar(select(Contact).where(Contact.phone == phone))
    if contact is None:
        contact = Contact(
            name=payload.name.strip(),
            phone=phone,
            email=str(payload.email) if payload.email else None,
            source=payload.source,
        )
        db.add(contact)
        db.flush()
    else:
        contact.name = payload.name.strip()
        if payload.email:
            contact.email = str(payload.email)

    existing = db.scalar(
        select(Enrollment).where(
            Enrollment.contact_id == contact.id,
            Enrollment.course_id == course.id,
        )
    )
    if existing is not None:
        raise ApiError(409, "CONFLICT", f"{contact.name} is already enrolled in {course.title}")

    batch_id = None
    if payload.batchId:
        batch_id = batch_or_404(db, course.id, payload.batchId).id

    enrolled_at = (
        datetime.combine(payload.enrolledAt, time.min) if payload.enrolledAt else utcnow()
    )
    enrollment = Enrollment(
        contact_id=contact.id,
        course_id=course.id,
        batch_id=batch_id,
        status="active",
        source=payload.source,
        enrolled_at=enrolled_at,
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return enrollment


def assign_batch(
    db: Session,
    course: Course,
    enrollment: Enrollment,
    batch_id: str | None,
) -> Enrollment:
    """Assign, move, or clear (batchId=null) a learner's cohort."""
    if batch_id is not None:
        batch_or_404(db, course.id, batch_id)
    enrollment.batch_id = batch_id
    db.commit()
    db.refresh(enrollment)
    return enrollment


def upsert_attendance(
    db: Session,
    batch: CourseBatch,
    payload: AttendanceUpsertRequest,
) -> Enrollment:
    """Mark one learner for one day. The mentor marks learners of their batch."""
    enrollment = learner_or_404(db, batch.course_id, payload.learnerId)
    if enrollment.batch_id != batch.id:
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Assign this learner to the batch before marking attendance",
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
    db.commit()
    db.refresh(enrollment)
    return enrollment


def sync_attendance_stub(db: Session, course: Course) -> Course:
    """Placeholder for the Google Meet import.

    The real Meet contract is not confirmed, so this only records that a sync
    was attempted. It must not invent attendance marks."""
    course.last_meet_sync_at = utcnow()
    db.commit()
    db.refresh(course)
    return course
