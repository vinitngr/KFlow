"""Admin enrollment + order actions (the dashboard's Enrollments feed).

Actions resolve either an enrollment id or an order id — order-only rows exist
when the unpaid-seat-hold policy is off, and the UI must be able to act on both
without knowing which one it is holding.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session

from kflow_db import Enrollment

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.dependencies import get_db, get_payment_gateway, get_settings, require_admin
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.payments import (
    DropResponse,
    EnrollmentListResponse,
    EnrollmentOrderRequest,
    EnrollmentOrderResponse,
    MarkPaidResponse,
    PaymentLinkResponse,
)
from kflow_api.services import enrollment_rows, enrollments
from kflow_api.services.activity import actor_from_user
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.courses import course_or_404
from kflow_api.services.settings import get_workspace_settings, payment_policy_of

router = APIRouter(tags=["enrollments"])


def _get_enrollment(db: Session, enrollment_id: str) -> Enrollment:
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise ApiError(404, "NOT_FOUND", f"No enrollment with id {enrollment_id}")
    return enrollment


def _order_response(db: Session, config: Settings, order) -> EnrollmentOrderResponse:
    ws = get_workspace_settings(db, config)
    return EnrollmentOrderResponse(
        order=enrollment_rows.order_out(order, payment_policy_of(ws)),
        enrollmentId=order.enrollment_id,
    )


@router.get("/enrollments", response_model=EnrollmentListResponse)
def list_enrollments(
    actor: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> EnrollmentListResponse:
    """Every enrollment + outstanding order, with payment state and actions."""
    rows, counts = enrollment_rows.enrollment_rows(db, config)
    return EnrollmentListResponse(rows=rows, counts=counts)


@router.post("/enrollments", response_model=EnrollmentOrderResponse, status_code=status.HTTP_201_CREATED)
def create_enrollment(
    payload: EnrollmentOrderRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    gateway=Depends(get_payment_gateway),
) -> EnrollmentOrderResponse:
    """Enroll a learner and create (or reuse) the payment order + link."""
    if not payload.phone or not payload.phone.strip():
        raise ApiError(400, "VALIDATION_ERROR", "A phone number is required")
    course_or_404(db, payload.courseId)
    order, _ = enrollments.enroll_with_payment(
        db,
        config,
        gateway,
        payload,
        idempotency_key=idempotency_key,
        actor=actor_from_user(actor),
    )
    return _order_response(db, config, order)


@router.post("/enrollments/{row_id}/payment-link", response_model=PaymentLinkResponse)
def regenerate_payment_link(
    row_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
    gateway=Depends(get_payment_gateway),
) -> PaymentLinkResponse:
    """Create a fresh payment link for an unpaid order (policy-capped)."""
    enrollment, order = enrollments.row_target(db, row_id)
    order = enrollments.order_for_row(db, enrollment, order)
    if order is None:
        raise ApiError(409, "CONFLICT", "This learner has no payment order")
    order = enrollments.regenerate_for_order(db, config, gateway, order)
    return PaymentLinkResponse(
        order=enrollment_rows.order_out(order, payment_policy_of(get_workspace_settings(db, config)))
    )


@router.post("/enrollments/{row_id}/mark-paid", response_model=MarkPaidResponse)
def mark_paid(
    row_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> MarkPaidResponse:
    """Record an off-platform payment after an admin verified the transfer."""
    enrollment, order = enrollments.row_target(db, row_id)
    order = enrollments.order_for_row(db, enrollment, order)
    if order is None:
        raise ApiError(409, "CONFLICT", "This learner has no payment order")
    order = enrollments.mark_order_paid(db, config, order, actor.id)
    enrollment = _get_enrollment(db, order.enrollment_id)  # mark-paid always ensures one
    return MarkPaidResponse(row=enrollment_rows.single_row(db, config, enrollment))


@router.post("/enrollments/{row_id}/drop", response_model=DropResponse)
def drop_enrollment(
    row_id: str,
    actor: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> DropResponse:
    """Human-only drop: releases the seat and closes a pending order."""
    enrollment, order = enrollments.row_target(db, row_id)
    if enrollment is None and order is None:
        raise ApiError(404, "NOT_FOUND", f"No enrollment or order with id {row_id}")
    enrollments.drop_row(db, enrollment, order, config=config, actor=actor_from_user(actor))
    return DropResponse(removedId=row_id)
