from __future__ import annotations
import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from kflow_db import Course, CourseAsset, CourseBatch, CourseSyllabus, Enrollment, Order
from kflow_db.base import utcnow
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_inputs import (
    BatchPatchRequest, CourseBatchInput, CourseCreateRequest, CourseDemoInput,
    CourseHolidayInput, CoursePatchRequest, CourseScheduleInput,
)
from kflow_api.services.activity import ActorRef, record_activity

from .course_helpers import next_batch_id, apply_schedule, _clean_optional

def add_batch(
    db: Session,
    course_id: str,
    payload: CourseBatchInput,
    *,
    commit: bool = True,
    actor: ActorRef | None = None,
    emit_event: bool = True,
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
    db.flush()
    if emit_event:
        course = db.get(Course, course_id)
        if course is not None:
            record_activity(
                db,
                type="batch.created",
                summary=f'Batch "{batch.name}" added to "{course.title}"',
                actor=actor,
                subject_type="batch",
                subject_id=batch.id,
                subject_label=batch.name,
                meta={
                    "courseId": course.id,
                    "courseTitle": course.title,
                    "capacity": batch.capacity,
                    "mentor": batch.mentor,
                    "status": batch.status,
                    "startDate": batch.start_date,
                    "endDate": batch.end_date,
                    "days": list(batch.days or []),
                    "startTime": batch.start_time,
                    "timezone": batch.timezone,
                },
            )
    if commit:
        db.commit()
        db.refresh(batch)
    return batch



def _batch_snapshot(batch: CourseBatch) -> dict[str, object]:
    return {
        "name": batch.name,
        "capacity": batch.capacity,
        "mentor": batch.mentor,
        "status": batch.status,
        "schedule": {
            "startDate": batch.start_date.isoformat() if batch.start_date else None,
            "endDate": batch.end_date.isoformat() if batch.end_date else None,
            "days": list(batch.days or []),
            "startTime": batch.start_time,
            "durationMinutes": batch.duration_minutes,
            "timezone": batch.timezone,
            # Track link changes without copying private meeting links into audit metadata.
            "meetUrlConfigured": bool(batch.meet_url),
            "holidays": list(batch.holidays or []),
        },
    }



def patch_batch(
    db: Session, batch: CourseBatch, payload: BatchPatchRequest, *, actor: ActorRef | None = None
) -> CourseBatch:
    """Apply only the fields the caller actually sent."""
    before = _batch_snapshot(batch)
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
    after = _batch_snapshot(batch)
    changed = [field for field in before if before[field] != after[field]]
    if changed:
        record_activity(
            db,
            type="batch.updated",
            summary=f'Batch "{batch.name}" updated: {", ".join(changed)}',
            actor=actor,
            subject_type="batch",
            subject_id=batch.id,
            subject_label=batch.name,
            meta={
                "courseId": batch.course_id,
                "changedFields": changed,
                "changes": {
                    field: {"from": before[field], "to": after[field]} for field in changed
                },
            },
        )
    db.commit()
    db.refresh(batch)
    return batch



def add_holiday(
    db: Session,
    batch: CourseBatch,
    payload: CourseHolidayInput,
    *,
    actor: ActorRef | None = None,
) -> CourseBatch:
    day = payload.date.isoformat()
    holidays = [item for item in (batch.holidays or []) if isinstance(item, dict)]
    if any(item.get("date") == day for item in holidays):
        raise ApiError(409, "CONFLICT", f"{day} is already a holiday for this batch")
    holidays.append({"date": day, "label": payload.label.strip()})
    holidays.sort(key=lambda item: item.get("date") or "")
    batch.holidays = holidays
    record_activity(
        db,
        type="batch.holiday_added",
        summary=f'Holiday {day} added to batch "{batch.name}"',
        actor=actor,
        subject_type="batch",
        subject_id=batch.id,
        subject_label=batch.name,
        meta={"courseId": batch.course_id, "date": day, "label": payload.label.strip()},
    )
    db.commit()
    db.refresh(batch)
    return batch



def remove_holiday(
    db: Session, batch: CourseBatch, day: str, *, actor: ActorRef | None = None
) -> CourseBatch:
    holidays = [item for item in (batch.holidays or []) if isinstance(item, dict)]
    remaining = [item for item in holidays if item.get("date") != day]
    if len(remaining) == len(holidays):
        raise ApiError(404, "NOT_FOUND", f"{day} is not a holiday for this batch")
    batch.holidays = remaining
    record_activity(
        db,
        type="batch.holiday_removed",
        summary=f'Holiday {day} removed from batch "{batch.name}"',
        actor=actor,
        subject_type="batch",
        subject_id=batch.id,
        subject_label=batch.name,
        meta={"courseId": batch.course_id, "date": day},
    )
    db.commit()
    db.refresh(batch)
    return batch



