"""Register prospects atomically without tags, activity, or enrollment."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_core import normalize_phone
from kflow_core.demo import demo_admission_status, demo_allowance_exhausted
from kflow_db import Course, DemoJoiner
from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.tool_demo import ToolDemoRequest, ToolDemoResponse
from kflow_api.services.contacts import contact_for_phone
from kflow_api.services.courses import batch_or_404
from kflow_api.services.course_demo import lock_demo_course
from kflow_api.services.settings import demo_policy_of, get_workspace_settings
from kflow_api.services.tool_courses import live_course_or_404
from kflow_api.services.tool_payments import tool_phone


def _result(course: Course, joiner: DemoJoiner, send_link: bool) -> ToolDemoResponse:
    title = course.title
    session = (
        course.demo_next_session.strftime("%Y-%m-%d %H:%M")
        if course.demo_next_session else None
    )
    outcome = joiner.status if joiner.status in {"approved", "pending", "waitlisted", "rejected"} else "status"
    meet_url: str | None = None
    if joiner.status == "approved":
        message = (
            f"Your demo registration for {title} is approved and your seat is confirmed."
            + (f" Demo session: {session}." if session else "")
        )
        if send_link and course.demo_meet_url:
            meet_url = course.demo_meet_url
            message += " Share the join link from meetUrl."
        else:
            message += " The team will share the joining details."
    elif joiner.status == "pending":
        message = (
            f"Your demo request for {title} is pending team approval."
            + (f" Demo session: {session}." if session else "")
            + " No Meet link is available yet; the team will confirm your seat and share joining details."
        )
    elif joiner.status == "waitlisted":
        message = (
            f"The demo for {title} is currently full, so you are on the waitlist. "
            "The team will contact you if a seat opens up."
        )
    elif joiner.status == "rejected":
        message = f"Your demo request for {title} was rejected. Contact the team for help."
    else:
        message = (
            f"{title}: demo status {joiner.status}."
            + (f" Demo session: {session}." if session else "")
        )
    return ToolDemoResponse(
        outcome=outcome,
        courseId=course.id,
        courseTitle=title,
        status=joiner.status,
        demoSession=session,
        meetUrl=meet_url,
        message=message,
    )


def request_demo(db: Session, settings: Settings, payload: ToolDemoRequest,
                 header_phone: str | None) -> ToolDemoResponse:
    phone = normalize_phone(tool_phone(header_phone, payload.phone))
    if not phone.startswith("+") or not phone[1:].isdigit() or not 7 <= len(phone[1:]) <= 15:
        raise ApiError(400, "VALIDATION_ERROR", "Provide a valid conversation phone number")
    policy = demo_policy_of(get_workspace_settings(db, settings))
    # Serialize registrations per course, including on SQLite where FOR UPDATE
    # is ignored. The reservation count and duplicate check share this transaction.
    lock_demo_course(db, payload.courseId)
    course = live_course_or_404(db, payload.courseId)
    if not course.demo_enabled:
        return ToolDemoResponse(
            outcome="unavailable",
            courseId=course.id,
            courseTitle=course.title,
            message=(
                f"{course.title} does not currently offer a demo class. "
                "You can share course details or contact the team."
            ),
        )
    if payload.batchId:
        batch_or_404(db, course.id, payload.batchId)
    rows = list(db.scalars(select(DemoJoiner).where(
        DemoJoiner.course_id == course.id,
    ).order_by(DemoJoiner.requested_at.desc(), DemoJoiner.id)))
    own = [row for row in rows if normalize_phone(row.phone) == phone]
    attended = sum(sum(1 for item in (row.history or [])
                       if isinstance(item, dict) and item.get("attended") is True)
                   for row in own)
    if demo_allowance_exhausted(attended, course.demo_max_per_learner):
        return ToolDemoResponse(
            outcome="allowance_exhausted",
            courseId=course.id,
            courseTitle=course.title,
            message=(
                f"You have already used your demo allowance for {course.title}. "
                "Contact the team if you need help."
            ),
        )
    if own:
        # Retries never reopen a rejected request or change an approved booking.
        result = _result(course, own[0], bool(policy["sendJoinLink"]))
        db.commit()
        return result
    reserved = sum(row.status in {"approved", "pending"} for row in rows)
    status = demo_admission_status(
        capacity=course.demo_capacity, reserved=reserved,
        auto_approve=bool(policy["autoApprove"]),
        waitlist_when_full=bool(policy["waitlistWhenFull"]),
    )
    if status == "full":
        return ToolDemoResponse(
            outcome="full",
            courseId=course.id,
            courseTitle=course.title,
            status="full",
            message=(
                f"The demo for {course.title} is full and the waitlist is closed. "
                "Contact the team for help."
            ),
        )
    contact_for_phone(db, name=payload.name, phone=phone,
                      email=str(payload.email), source="demo")
    joiner = DemoJoiner(
        course_id=course.id, name=payload.name, phone=phone, email=str(payload.email),
        source="WhatsApp demo class", note=payload.note,
        preferred_batch_id=payload.batchId, status=status, history=[],
        assigned_seat="Demo seat reserved" if status in {"approved", "pending"} else None,
    )
    db.add(joiner)
    result = _result(course, joiner, bool(policy["sendJoinLink"]))
    db.commit()
    return result
