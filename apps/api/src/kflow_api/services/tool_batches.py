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
from kflow_api.schemas.tool_batches import ToolBatchRequest, ToolBatchResponse
from kflow_api.services.batch_calendar import scheduled_session_dates
from kflow_api.services.contacts import phone_candidates
from kflow_api.services.course_learners import batch_enrolled_count
from kflow_api.services.enrollments import class_access_allowed, order_for_row
from kflow_api.services.settings import enrollment_policy_of, get_workspace_settings
from kflow_api.services.tool_payments import tool_phone

_WEEKDAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


def _days_label(batch: CourseBatch) -> str:
    labels = [_WEEKDAYS[int(day)] for day in (batch.days or []) if 0 <= int(day) <= 6]
    return ", ".join(labels) if labels else "days TBD"


def _schedule_line(batch: CourseBatch) -> str:
    duration = f"{batch.duration_minutes} min" if batch.duration_minutes > 0 else "duration TBD"
    return (
        f"{_days_label(batch)} at {batch.start_time or 'time TBD'} "
        f"({duration}, {batch.timezone or 'timezone TBD'})"
    )


def _dates_line(batch: CourseBatch) -> str:
    return f"{batch.start_date or 'TBD'} to {batch.end_date or 'TBD'}"


def _seats_line(db: Session, batch: CourseBatch) -> str:
    if batch.capacity <= 0:
        return "Seats: no cap"
    enrolled = batch_enrolled_count(db, batch.id)
    return f"Seats: {max(batch.capacity - enrolled, 0)}/{batch.capacity} left"


def _next_session(batch: CourseBatch) -> str | None:
    today = utcnow().date()
    upcoming = [day for day in scheduled_session_dates(batch) if day >= today]
    return upcoming[0].isoformat() if upcoming else None


def _holiday_lines(batch: CourseBatch) -> list[str]:
    holidays = sorted(
        (item for item in (batch.holidays or []) if isinstance(item, dict)),
        key=lambda item: str(item.get("date") or ""),
    )
    if not holidays:
        return ["No holidays listed."]
    lines = []
    for item in holidays:
        day = str(item.get("date") or "TBD")
        label = str(item.get("label") or "").strip()
        lines.append(f"- {day} — {label}" if label else f"- {day}")
    return lines


def _overview_lines(db: Session, batch: CourseBatch) -> list[str]:
    lines = [
        f"{batch.course.title} ({batch.course.id})",
        f"Batch: {batch.name} ({batch.status}) | Batch ID: {batch.id}",
    ]
    if batch.mentor:
        lines.append(f"Mentor: {batch.mentor}")
    lines.extend([
        f"Schedule: {_schedule_line(batch)}",
        f"Dates: {_dates_line(batch)}",
        _seats_line(db, batch),
    ])
    next_session = _next_session(batch)
    if next_session:
        lines.append(f"Next session: {next_session}")
    return lines


def _schedule_lines(batch: CourseBatch) -> list[str]:
    lines = [
        f"Schedule: {_schedule_line(batch)}",
        f"Dates: {_dates_line(batch)}",
    ]
    next_session = _next_session(batch)
    if next_session:
        lines.append(f"Next session: {next_session}")
    return lines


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
        return ToolBatchResponse(
            result=(
                f"No active enrollment was found for this conversation in {batch.name} "
                f"({batch.course.title}), so no Meet link is available. If the learner is "
                "enrolled in a different batch, check their enrollment records first; "
                "contact the team if this looks wrong."
            ),
        )
    policy = enrollment_policy_of(get_workspace_settings(db, settings))
    order = order_for_row(db, enrollment, None)
    if not class_access_allowed(order, policy):
        return ToolBatchResponse(
            result=(
                f"Enrollment found in {batch.name} ({batch.course.title}), but class access "
                "is not enabled yet because payment is still pending. Complete the pending "
                "payment or contact the team."
            ),
        )
    if not batch.meet_url:
        return ToolBatchResponse(
            result=(
                f"Class access is allowed for {batch.name} ({batch.course.title}), but no "
                "Meet link has been configured for this batch yet. The team can help."
            ),
        )
    return ToolBatchResponse(
        result=(
            f"Class access allowed for {batch.name} ({batch.course.title}).\n"
            f"Meet link: {batch.meet_url}\n"
            f"Schedule: {_schedule_line(batch)}"
        ),
    )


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

    blocks = {
        "overview": _overview_lines(db, batch),
        "schedule": _schedule_lines(batch),
        "holidays": _holiday_lines(batch),
        "seats": [_seats_line(db, batch)],
    }
    if payload.section == "all":
        rendered = "\n\n".join(
            f"{name.title()}:\n" + "\n".join(lines) for name, lines in blocks.items()
        )
        rendered += (
            "\n\nMeet link: call get_batch with section=\"access\" and the conversation phone "
            "to verify class access."
        )
        return ToolBatchResponse(result=rendered)
    return ToolBatchResponse(result="\n".join(blocks[payload.section]))
