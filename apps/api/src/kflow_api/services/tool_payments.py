"""Agent-facing enrollment/payment tools (Kipps → KFlow).

The WhatsApp phone number is the conversation identity: reads and writes are
phone-locked, so the agent can only ever touch its own learner's data. Money
is never confirmed by chat — status tools report gateway-webhook truth only.
"""

from __future__ import annotations

from kflow_api.services.activity import KIPPS_ACTOR

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import Contact, Course, Enrollment, Order

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.plugins.tool_identity import is_unresolved_placeholder
from kflow_api.schemas.tool_payments import (
    ToolEnrollRequest,
    ToolEnrollResponse,
    ToolOrderRequest,
    ToolOrderStatusResponse,
    ToolPaymentOrderOut,
)
from kflow_api.services import contacts as contact_service
from kflow_api.services import enrollments


def tool_phone(header_phone: str | None, body_phone: str | None) -> str:
    """Resolve the conversation identity for a tool call.

    Preference order: the `X-Phone-Number` header (when present), then the
    `phone` tool argument. Kipps injects the conversation phone into the agent
    prompt, not into HTTP headers, so the argument is the production path; the
    API key already authenticates the caller, and the phone only says which
    conversation the call serves. When both are present they must agree — a
    mismatch means the agent sent the wrong number.
    """
    header = (header_phone or "").strip()
    body = (body_phone or "").strip()
    if is_unresolved_placeholder(header):
        header = ""
    if is_unresolved_placeholder(body):
        body = ""
    if header and body and header != body:
        raise ApiError(
            400,
            "PHONE_MISMATCH",
            "The phone in the request body does not match the conversation identity",
        )
    if header:
        return header
    if body:
        return body
    raise ApiError(
        400,
        "MISSING_PHONE_IDENTITY",
        "Send the X-Phone-Number header or the phone argument for the conversation this call belongs to",
    )


def contact_for_phone(db: Session, phone: str) -> Contact | None:
    return contact_service.find_contact_by_phone(db, phone)


def _order_out(order: Order) -> ToolPaymentOrderOut:
    """Slim agent view: what the learner can act on, nothing internal."""
    return ToolPaymentOrderOut(
        orderId=order.id,
        status=order.status,
        amount=order.amount,
        currency=order.currency,
        paid=order.status == "paid",
        paymentUrl=order.payment_url if order.status == "pending" else None,
    )


def _latest_order(db: Session, contact_id: str, course_id: str) -> Order | None:
    return db.scalar(
        select(Order)
        .where(Order.contact_id == contact_id, Order.course_id == course_id)
        .order_by(Order.created_at.desc(), Order.id)
        .limit(1)
    )


def _already_enrolled_response(
    enrollment: Enrollment, *, tool: str, paid: bool | None = None,
) -> ToolEnrollResponse:
    status = enrollment.status
    title = enrollment.course.title
    if paid:
        summary = (
            f"Already enrolled in {title} ({status}) and payment is confirmed as paid. "
            "No new enrollment or payment order was created; do not ask the learner to pay again."
        )
    elif paid is False:
        summary = (
            f"Already has a {status} enrollment in {title}, but payment is not confirmed as paid. "
            "No new enrollment was created; use check_payment_status to check the order and share the "
            "payment link, or call enroll_learner if a fresh link is needed."
        )
    else:
        summary = (
            f"Already has a {status} enrollment in {title}. No new enrollment or payment order was created. "
            "Do not ask them to pay again; use check_payment_status if they ask about payment."
        )
    return ToolEnrollResponse(tool=tool, outcome="already_enrolled", summary=summary)


_FRIENDLY_TOOL_ERROR_CODES = {
    "ALREADY_ENROLLED",
    "CONFLICT",
    "NOT_FOUND",
    "VALIDATION_ERROR",
    "IDEMPOTENCY_CONFLICT",
}


def _friendly_tool_error(db: Session, error: ApiError, *, tool: str) -> ToolEnrollResponse:
    """Turn a business-rule refusal into a clear tool result for the agent."""
    if error.code not in _FRIENDLY_TOOL_ERROR_CODES:
        raise error
    # The failed attempt may have flushed contact updates; don't persist them.
    db.rollback()
    return ToolEnrollResponse(
        tool=tool,
        outcome="not_allowed",
        summary=error.message,
    )


def _existing_enrollment_after_conflict(
    db: Session, phone: str, course_id: str, error: ApiError, *, tool: str,
) -> ToolEnrollResponse:
    if error.code != "ALREADY_ENROLLED":
        return _friendly_tool_error(db, error, tool=tool)
    # The attempted contact update must not be committed when enrollment is refused.
    db.rollback()
    contact = contact_for_phone(db, phone)
    enrollment = (
        enrollments.existing_active_enrollment(db, contact.id, course_id)
        if contact else None
    )
    if enrollment is None:
        return _friendly_tool_error(db, error, tool=tool)
    latest = _latest_order(db, enrollment.contact_id, enrollment.course_id)
    paid = latest.status == "paid" if latest is not None else False
    return _already_enrolled_response(enrollment, tool=tool, paid=paid)


def phone_locked_order(db: Session, phone: str, payload: ToolOrderRequest) -> Order | None:
    """Find the order this conversation may see, or None when nothing matches.

    An order id that belongs to a different phone is reported as not found —
    the agent must never be able to enumerate other learners' orders.
    """
    contact = contact_for_phone(db, phone)
    if payload.orderId:
        order = db.get(Order, payload.orderId.strip().lstrip("#"))
        if order is None or contact is None or order.contact_id != contact.id:
            raise ApiError(404, "NOT_FOUND", "No payment order for this phone")
        return order
    if payload.courseId:
        if contact is None:
            return None
        return _latest_order(db, contact.id, payload.courseId)
    raise ApiError(400, "VALIDATION_ERROR", "Send courseId or orderId to look up the payment")


def _fallback_learner_name(email: str | None) -> str:
    if not email:
        return "Learner"
    local = str(email).split("@", 1)[0]
    cleaned = " ".join(local.replace(".", " ").replace("_", " ").replace("-", " ").split())
    return cleaned.title()[:120] if cleaned else "Learner"


def enroll_learner(
    db: Session,
    settings: Settings,
    gateway,
    payload: ToolEnrollRequest,
    header_phone: str | None,
) -> ToolEnrollResponse:
    phone = tool_phone(header_phone, payload.phone)
    payload.phone = phone
    existing = contact_for_phone(db, phone)
    if not payload.name:
        if existing is not None and existing.name and not contact_service.is_placeholder_name(
            existing.name, existing.phone
        ):
            payload.name = existing.name
        else:
            payload.name = _fallback_learner_name(str(payload.email) if payload.email else None)
    had_enrollment = (
        enrollments.existing_active_enrollment(db, existing.id, payload.courseId) is not None
        if existing is not None else False
    )
    try:
        order, enrollment = enrollments.enroll_with_payment(
            db, settings, gateway, payload,
            idempotency_key=payload.idempotencyKey, actor=KIPPS_ACTOR,
        )
    except ApiError as error:
        return _existing_enrollment_after_conflict(
            db, phone, payload.courseId, error, tool="enroll_learner",
        )
    if order.status == "paid" and enrollment is not None:
        return _already_enrolled_response(enrollment, tool="enroll_learner", paid=True)
    course = order.course
    if order.status == "pending":
        summary = (
            f"Already registered for {course.title} — payment is still pending. "
            "Share the paymentUrl with the learner; do not create another enrollment."
            if had_enrollment else
            f"Payment link ready for {course.title} ({order.amount} {order.currency}). "
            "Share the paymentUrl with the learner."
        )
        outcome = "payment_ready"
    else:
        summary = (
            f"Enrollment exists for {course.title}, but the last payment order is {order.status} "
            "and no fresh payment link could be created right now. Do not say payment is confirmed; "
            "the team may need to help."
        )
        outcome = "not_allowed"
    return ToolEnrollResponse(
        tool="enroll_learner",
        outcome=outcome,
        orderId=order.id,
        orderStatus=order.status,
        paymentUrl=order.payment_url if order.status == "pending" else None,
        summary=summary,
    )


def create_order(
    db: Session,
    settings: Settings,
    gateway,
    payload: ToolOrderRequest,
    header_phone: str | None,
) -> ToolEnrollResponse:
    phone = tool_phone(header_phone, payload.phone)
    course = db.get(Course, payload.courseId or "")
    if course is None:
        return _friendly_tool_error(
            db, ApiError(404, "NOT_FOUND", f"No course with id {payload.courseId}"),
            tool="create_order",
        )
    existing_contact = contact_for_phone(db, phone)
    if existing_contact is None:
        return _friendly_tool_error(
            db,
            ApiError(400, "VALIDATION_ERROR", "No learner found for this phone. Use enroll_learner first."),
            tool="create_order",
        )
    from kflow_api.schemas.payments import EnrollmentOrderRequest

    request = EnrollmentOrderRequest(
        name=existing_contact.name,
        phone=phone,
        email=existing_contact.email,
        courseId=payload.courseId or "",
        batchId=payload.batchId,
        source="order",
    )
    try:
        order, enrollment = enrollments.enroll_with_payment(
            db, settings, gateway, request,
            idempotency_key=payload.idempotencyKey, actor=KIPPS_ACTOR,
        )
    except ApiError as error:
        return _existing_enrollment_after_conflict(
            db, phone, request.courseId, error, tool="create_order",
        )
    if order.status == "paid" and enrollment is not None:
        return _already_enrolled_response(enrollment, tool="create_order")
    return ToolEnrollResponse(
        tool="create_order",
        orderId=order.id,
        orderStatus=order.status,
        paymentUrl=order.payment_url if order.status == "pending" else None,
        summary=(
            f"Order {order.id} for {course.title} ({order.amount} {order.currency}). "
            "Share the paymentUrl with the learner."
        ),
    )


def payment_status(
    db: Session,
    settings: Settings,
    payload: ToolOrderRequest,
    header_phone: str | None,
) -> ToolOrderStatusResponse:
    phone = tool_phone(header_phone, payload.phone)
    order = phone_locked_order(db, phone, payload)
    if order is None:
        return ToolOrderStatusResponse(
            tool="check_payment_status",
            order=None,
            summary="No payment order yet for this learner and course. Use enroll_learner after the learner chooses a course.",
        )
    status = order.status
    summary = {
        "paid": "Paid — payment confirmed; the learner is enrolled.",
        "pending": (
            "Already registered — awaiting payment. Share the payment link again."
            if order.enrollment is not None and order.payment_url
            else "Awaiting payment — share the payment link again."
            if order.payment_url
            else "Awaiting a payment link — call enroll_learner to get one."
        ),
        "failed": (
            "The last payment attempt failed — call enroll_learner for a fresh link."
        ),
        "cancelled": "This order was closed — use enroll_learner to start a new enrollment or payment link.",
    }.get(status, f"Order status: {status}.")
    return ToolOrderStatusResponse(
        tool="check_payment_status",
        order=_order_out(order),
        summary=summary,
    )


def regenerate_link(
    db: Session,
    settings: Settings,
    gateway,
    payload: ToolOrderRequest,
    header_phone: str | None,
) -> ToolEnrollResponse:
    phone = tool_phone(header_phone, payload.phone)
    order = phone_locked_order(db, phone, payload)
    if order is None:
        return ToolEnrollResponse(
            tool="regenerate_payment_link",
            outcome="not_allowed",
            summary="No payment order was found for this learner and course. Use enroll_learner first.",
        )
    try:
        order = enrollments.regenerate_for_order(db, settings, gateway, order)
    except ApiError as error:
        return _friendly_tool_error(db, error, tool="regenerate_payment_link")
    course = order.course
    return ToolEnrollResponse(
        tool="regenerate_payment_link",
        orderId=order.id,
        orderStatus=order.status,
        paymentUrl=order.payment_url,
        summary=(
            f"A fresh payment link for {course.title} is ready. Share the new paymentUrl."
        ),
    )
