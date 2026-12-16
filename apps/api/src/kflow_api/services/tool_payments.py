"""Agent-facing enrollment/payment tools (Kipps → KFlow).

The WhatsApp phone number is the conversation identity: reads and writes are
phone-locked, so the agent can only ever touch its own learner's data. Money
is never confirmed by chat — status tools report gateway-webhook truth only.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import Contact, Course, Order

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.tool_payments import (
    ToolEnrollRequest,
    ToolEnrollResponse,
    ToolOrderRequest,
    ToolOrderStatusResponse,
    ToolPaymentOrderOut,
)
from kflow_api.services import enrollments
from kflow_api.services.enrollments import policies


def tool_phone(settings: Settings, header_phone: str | None, body_phone: str | None) -> str:
    """Resolve the conversation identity for a tool call.

    Production requires the `X-Phone-Number` header; development also accepts
    the body phone so the flow can be tested without the channel. When both are
    present they must agree — a mismatch means the agent sent the wrong number.
    """
    header = (header_phone or "").strip()
    body = (body_phone or "").strip()
    if header and body and header != body:
        raise ApiError(
            400,
            "PHONE_MISMATCH",
            "The phone in the request body does not match the conversation identity",
        )
    if header:
        return header
    if body:
        if settings.is_production:
            raise ApiError(
                400,
                "MISSING_PHONE_IDENTITY",
                "Send the X-Phone-Number header for the conversation this call belongs to",
            )
        return body
    raise ApiError(
        400,
        "MISSING_PHONE_IDENTITY",
        "Send the X-Phone-Number header for the conversation this call belongs to",
    )


def contact_for_phone(db: Session, phone: str) -> Contact | None:
    return db.scalar(select(Contact).where(Contact.phone == phone))


def _order_out(order: Order, payment_policy: dict) -> ToolPaymentOrderOut:
    from kflow_core import is_overdue
    from kflow_db import utcnow

    return ToolPaymentOrderOut(
        orderId=order.id,
        status=order.status,
        amount=order.amount,
        currency=order.currency,
        paid=order.status == "paid",
        paidAmount=(order.paid_amount_minor / 100) if order.paid_amount_minor is not None else None,
        paymentUrl=order.payment_url if order.status == "pending" else None,
        linkExpiresAt=order.link_expires_at,
        overdue=is_overdue(
            utcnow(),
            link_expires_at=order.link_expires_at,
            created_at=order.created_at,
            expiry_minutes=int(payment_policy["paymentLinkExpiryMinutes"]),
            grace_days=int(payment_policy["paymentGraceDays"]),
        ),
    )


def _latest_order(db: Session, contact_id: str, course_id: str) -> Order | None:
    return db.scalar(
        select(Order)
        .where(Order.contact_id == contact_id, Order.course_id == course_id)
        .order_by(Order.created_at.desc(), Order.id)
        .limit(1)
    )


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


def enroll_learner(
    db: Session,
    settings: Settings,
    gateway,
    payload: ToolEnrollRequest,
    header_phone: str | None,
) -> ToolEnrollResponse:
    phone = tool_phone(settings, header_phone, payload.phone)
    payload.phone = phone
    order, enrollment = enrollments.enroll_with_payment(
        db,
        settings,
        gateway,
        payload,
        idempotency_key=payload.idempotencyKey,
    )
    course = order.course
    return ToolEnrollResponse(
        tool="enroll_learner",
        orderId=order.id,
        orderStatus=order.status,
        enrollmentId=enrollment.id if enrollment else None,
        paymentUrl=order.payment_url,
        summary=(
            f"Payment link ready for {course.title} ({order.amount} {order.currency}). "
            "Share the paymentUrl with the learner."
        ),
    )


def create_order(
    db: Session,
    settings: Settings,
    gateway,
    payload: ToolOrderRequest,
    header_phone: str | None,
) -> ToolEnrollResponse:
    phone = tool_phone(settings, header_phone, payload.phone)
    course = db.get(Course, payload.courseId or "")
    if course is None:
        raise ApiError(404, "NOT_FOUND", f"No course with id {payload.courseId}")
    existing_contact = contact_for_phone(db, phone)
    if existing_contact is None:
        raise ApiError(400, "VALIDATION_ERROR", "Enroll the learner first (enroll_learner)")
    from kflow_api.schemas.payments import EnrollmentOrderRequest

    request = EnrollmentOrderRequest(
        name=existing_contact.name,
        phone=phone,
        email=existing_contact.email,
        courseId=payload.courseId or "",
        batchId=payload.batchId,
        source="order",
    )
    order, enrollment = enrollments.enroll_with_payment(
        db,
        settings,
        gateway,
        request,
        idempotency_key=payload.idempotencyKey,
    )
    return ToolEnrollResponse(
        tool="create_order",
        orderId=order.id,
        orderStatus=order.status,
        enrollmentId=enrollment.id if enrollment else None,
        paymentUrl=order.payment_url,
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
    phone = tool_phone(settings, header_phone, payload.phone)
    order = phone_locked_order(db, phone, payload)
    if order is None:
        return ToolOrderStatusResponse(
            tool="check_payment_status",
            order=None,
            summary="No payment order yet for this learner and course.",
        )
    _, payment_policy = policies(db, settings)
    status = order.status
    summary = {
        "paid": "Payment received — the learner is enrolled.",
        "pending": (
            "Payment is awaiting. Share the paymentUrl again if needed."
            if order.payment_url
            else "Payment is awaiting a payment link."
        ),
        "failed": "The last payment attempt failed; a new link can be generated.",
        "cancelled": "The order was closed. Enroll again to create a new one.",
    }.get(status, f"Order status: {status}.")
    return ToolOrderStatusResponse(
        tool="check_payment_status",
        order=_order_out(order, payment_policy),
        summary=summary,
    )


def regenerate_link(
    db: Session,
    settings: Settings,
    gateway,
    payload: ToolOrderRequest,
    header_phone: str | None,
) -> ToolEnrollResponse:
    phone = tool_phone(settings, header_phone, payload.phone)
    order = phone_locked_order(db, phone, payload)
    if order is None:
        raise ApiError(404, "NOT_FOUND", "No payment order for this phone")
    order = enrollments.regenerate_for_order(db, settings, gateway, order)
    course = order.course
    return ToolEnrollResponse(
        tool="regenerate_payment_link",
        orderId=order.id,
        orderStatus=order.status,
        enrollmentId=order.enrollment_id,
        paymentUrl=order.payment_url,
        summary=(
            f"A fresh payment link for {course.title} is ready. Share the new paymentUrl."
        ),
    )
