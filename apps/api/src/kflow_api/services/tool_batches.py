"""Batch details and phone-gated Google Meet access for the Kipps agent.

Course lookup (`get_course`) never returns Meet URLs. A learner can get the
class link only through `get_batch(section="access")`, which verifies the
conversation phone has an active enrollment in that exact batch and that the
workspace access policy allows the learner to attend.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_core import ACTIVE_ENROLLMENT_STATUSES, normalize_phone
from kflow_db import Contact, CourseBatch, Enrollment, utcnow

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.plugins.tool_identity import is_unresolved_placeholder
from kflow_api.schemas.tool_batches import (
    ToolBatchAccessOut,
    ToolBatchHolidayOut,
    ToolBatchRequest,
    ToolBatchResponse,
    ToolBatchScheduleOut,
    ToolBatchSeatsOut,
)
from kflow_api.services.batch_calendar import scheduled_session_dates
from kflow_api.services.contacts import phone_candidates
from kflow_api.services.course_learners import batch_enrolled_count
from kflow_api.services.enrollments import class_access_allowed, order_for_row
from kflow_api.services.settings import enrollment_policy_of, get_workspace_settings
from kflow_api.services.tool_payments import tool_phone


def _next_session(batch: CourseBatch) -> str | None:
    today = utcnow().date()
    upcoming = [day for day in scheduled_session_dates(batch) if day >= today]
    return upcoming[0].isoformat() if upcoming else None


def _schedule_out(batch: CourseBatch) -> ToolBatchScheduleOut:
    return ToolBatchScheduleOut(
        days=list(batch.days or []),
        startTime=batch.start_time,
        durationMinutes=batch.duration_minutes,
        timezone=batch.timezone,
        startDate=batch.start_date,
        endDate=batch.end_date,
        nextSession=_next_session(batch),
    )


def _seats_out(db: Session, batch: CourseBatch) -> ToolBatchSeatsOut:
    enrolled = batch_enrolled_count(db, batch.id)
    seats_left = max(batch.capacity - enrolled, 0) if batch.capacity > 0 else None
    return ToolBatchSeatsOut(capacity=batch.capacity, enrolled=enrolled, seatsLeft=seats_left)


def _holidays_out(batch: CourseBatch) -> list[ToolBatchHolidayOut]:
    holidays = sorted(
        (item for item in (batch.holidays or []) if isinstance(item, dict)),
        key=lambda item: str(item.get("date") or ""),
    )
    return [
        ToolBatchHolidayOut(
            date=str(item.get("date") or "TBD"),
            label=str(item.get("label") or "").strip(),
        )
        for item in holidays
    ]


def _base_response(batch: CourseBatch, section: str) -> ToolBatchResponse:
    return ToolBatchResponse(
        batchId=batch.id,
        batchName=batch.name,
        status=batch.status,
        courseId=batch.course.id,
        courseTitle=batch.course.title,
        mentor=batch.mentor,
        section=section,
    )


def _validate_phone(phone: str) -> str:
    if not phone.startswith("+") or not phone[1:].isdigit() or not 7 <= len(phone[1:]) <= 15:
        raise ApiError(400, "VALIDATION_ERROR", "Provide a valid conversation phone number")
    return phone


def _access_result(
    db: Session,
    settings: Settings,
    batch: CourseBatch,
    phone: str,
) -> ToolBatchResponse:
    phone = _validate_phone(phone)
    response = _base_response(batch, "access")
    response.schedule = _schedule_out(batch)
    response.nextSession = response.schedule.nextSession
    contact_ids = list(
        db.scalars(select(Contact.id).where(Contact.phone.in_(phone_candidates(phone))))
    )
    enrollment = (
        db.scalar(
            select(Enrollment)
            .where(
                Enrollment.course_id == batch.course_id,
                Enrollment.batch_id == batch.id,
                Enrollment.contact_id.in_(contact_ids),
                Enrollment.status.in_(ACTIVE_ENROLLMENT_STATUSES),
            )
            .order_by(Enrollment.enrolled_at.desc(), Enrollment.id)
            .limit(1)
        )
        if contact_ids else None
    )
    if enrollment is None:
        response.access = ToolBatchAccessOut(
            allowed=False,
            reason=(
                f"No active enrollment was found for this conversation in {batch.name} "
                f"({batch.course.title}), so no Meet link is available. If the learner is "
                "enrolled in a different batch, check their enrollment records first; "
                "contact the team if this looks wrong."
            ),
        )
        return response
    policy = enrollment_policy_of(get_workspace_settings(db, settings))
    order = order_for_row(db, enrollment, None)
    if not class_access_allowed(order, policy):
        response.access = ToolBatchAccessOut(
            allowed=False,
            reason=(
                f"Enrollment found in {batch.name} ({batch.course.title}), but class access "
                "is not enabled yet because payment is still pending. Complete the pending "
                "payment or contact the team."
            ),
        )
        return response
    if not batch.meet_url:
        response.access = ToolBatchAccessOut(
            allowed=True,
            reason=(
                f"Class access is allowed for {batch.name} ({batch.course.title}), but no "
                "Meet link has been configured for this batch yet. The team can help."
            ),
        )
        return response
    response.access = ToolBatchAccessOut(
        allowed=True,
        reason=f"Class access allowed for {batch.name} ({batch.course.title}).",
        meetUrl=batch.meet_url,
    )
    return response


def _optional_phone(header_phone: str | None, body_phone: str | None) -> str | None:
    header = "" if is_unresolved_placeholder(header_phone) else (header_phone or "").strip()
    body = "" if is_unresolved_placeholder(body_phone) else (body_phone or "").strip()
    if not header and not body:
        return None
    return normalize_phone(tool_phone(header, body))


def get_batch(
    db: Session,
    settings: Settings,
    payload: ToolBatchRequest,
    header_phone: str | None,
) -> ToolBatchResponse:
    batch = db.get(CourseBatch, payload.batchId)
    if batch is None or batch.course is None or batch.course.status != "Live":
        raise ApiError(404, "NOT_FOUND", f"No live batch with id {payload.batchId}")

    if payload.section == "access":
        phone = normalize_phone(tool_phone(header_phone, payload.phone))
        return _access_result(db, settings, batch, phone)

    phone = _optional_phone(header_phone, payload.phone)
    if phone is not None:
        _validate_phone(phone)

    response = _base_response(batch, payload.section)
    if payload.section in ("overview", "schedule", "all"):
        response.schedule = _schedule_out(batch)
        response.nextSession = response.schedule.nextSession
    if payload.section in ("overview", "seats", "all"):
        response.seats = _seats_out(db, batch)
    if payload.section in ("holidays", "all"):
        response.holidays = _holidays_out(batch)
    if payload.section == "all":
        response.note = (
            'Call get_batch with section="access" and the conversation phone '
            "to verify class access and get the Meet link."
        )
    return response
