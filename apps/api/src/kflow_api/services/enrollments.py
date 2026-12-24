"""Enrollment + order orchestration (the money path).

Contacts are reused by phone; one person can hold many enrollments. Every
write here enforces the workspace enrollment/payment policies so the admin
panel, the agent tools, and the webhook behave identically. The gateway
boundary stays in `services/payments.py`; this module never touches a provider.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kflow_core import (
    ACTIVE_ENROLLMENT_STATUSES,
    apply_transition,
    evaluate_enrollment,
    grace_ends_at,
    is_overdue,
    normalize_phone,
    to_subunits,
)
from kflow_db import Contact, Course, CourseBatch, Enrollment, Order, utcnow

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.payments import EnrollmentOrderRequest
from kflow_api.services import contacts as contact_service
from kflow_api.services import tags
from kflow_api.services.payments import (
    ACTIVE_ORDER_STATUSES,
    call_gateway,
    create_link_for_order,
    new_order_id,
)
from kflow_api.services.settings import (
    enrollment_policy_of,
    get_workspace_settings,
    payment_policy_of,
)


def policies(db: Session, config: Settings) -> tuple[dict, dict]:
    """(enrollment policy, payment policy) from the workspace settings row."""
    ws = get_workspace_settings(db, config)
    return enrollment_policy_of(ws), payment_policy_of(ws)


def contact_for_phone(db: Session, *, name: str, phone: str, email: str | None) -> Contact:
    """One contact row per normalized phone across chat, orders, demos, and manual entry."""
    # Same phone + different entered name keeps the existing contact name.
    contact = contact_service.contact_for_phone(
        db,
        name=name,
        phone=phone,
        email=email,
        source="order",
        overwrite_name=False,
    )
    # Enrollment email is the one the mentor admits to Google Meet, so a newly
    # provided email replaces an older contact email.
    incoming_email = (email or "").strip()
    if incoming_email and contact.email != incoming_email:
        contact.email = incoming_email
    return contact


def _email_required(contact: Contact, policy: dict) -> bool:
    if not policy.get("requireEmail"):
        return False
    return not contact.email


def _auto_batch(db: Session, course: Course) -> CourseBatch | None:
    """First open batch with a seat, when the policy auto-assigns one."""
    counts = _batch_counts(db, course.id)
    for batch in sorted(course.batches, key=lambda item: (item.created_at, item.id)):
        if batch.status != "enrolling":
            continue
        capacity = batch.capacity
        if capacity <= 0 or counts.get(batch.id, 0) < capacity:
            return batch
    return None


def _batch_counts(db: Session, course_id: str) -> dict[str, int]:
    rows = db.execute(
        select(Enrollment.batch_id, func.count())
        .where(
            Enrollment.course_id == course_id,
            Enrollment.status.in_(ACTIVE_ENROLLMENT_STATUSES),
            Enrollment.batch_id.is_not(None),
        )
        .group_by(Enrollment.batch_id)
    ).all()
    return {batch_id: count for batch_id, count in rows if batch_id}


def resolve_batch(
    db: Session,
    course: Course,
    batch_id: str | None,
    policy: dict,
) -> CourseBatch | None:
    """Pick the batch for a new enrollment, honoring auto-assign."""
    if batch_id:
        batch = db.get(CourseBatch, batch_id)
        if batch is None or batch.course_id != course.id:
            raise ApiError(404, "NOT_FOUND", f"No batch {batch_id} on course {course.id}")
        return batch
    if policy.get("autoAssignDefaultBatch"):
        return _auto_batch(db, course)
    return None


def eligibility_error(course: Course, batch: CourseBatch | None, policy: dict, counts: dict[str, int]) -> ApiError | None:
    """Map the pure eligibility rule onto the API error envelope."""
    decision = evaluate_enrollment(
        course_status=course.status,
        batch_status=batch.status if batch else None,
        batch_capacity=batch.capacity if batch else 0,
        enrolled_count=counts.get(batch.id, 0) if batch else 0,
        require_batch=bool(policy.get("requireBatch")),
        require_live_course=bool(policy.get("requireLiveCourse")),
        enforce_capacity=bool(policy.get("enforceBatchCapacity")),
    )
    if decision.allowed:
        return None
    return ApiError(409, "CONFLICT", decision.message or "Enrollment is not allowed")


from kflow_api.services.activity import ActorRef, actor_from_id, record_activity
from kflow_api.services.activity_commerce import enrollment_created, order_activity


def enroll_with_payment(
    db: Session,
    config: Settings,
    gateway,
    payload: EnrollmentOrderRequest,
    *,
    idempotency_key: str | None = None,
    actor: ActorRef | None = None,
) -> tuple[Order, Enrollment | None]:
    """Enroll a contact and create the payment order + link (or reuse them).

    Re-running the call for the same learner never duplicates side effects: a
    pending/failed order for the same contact+course is returned as-is (its
    link is regenerated when it expired, subject to policy), and the
    idempotency key short-circuits provider retries.
    """
    if not payload.phone or not payload.phone.strip():
        raise ApiError(400, "VALIDATION_ERROR", "A phone number is required")
    enrollment_policy, payment_policy = policies(db, config)
    course = db.get(Course, payload.courseId)
    if course is None:
        raise ApiError(404, "NOT_FOUND", f"No course with id {payload.courseId}")

    if idempotency_key:
        order = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
        if order is not None:
            if (
                normalize_phone(order.contact.phone) != normalize_phone(payload.phone or "")
                or order.course_id != payload.courseId
            ):
                raise ApiError(409, "IDEMPOTENCY_CONFLICT", "This request key belongs to a different enrollment")
            return order, order.enrollment

    contact = contact_for_phone(
        db,
        name=(payload.name or "").strip(),
        phone=payload.phone.strip(),
        email=str(payload.email) if payload.email else None,
    )
    if _email_required(contact, enrollment_policy):
        raise ApiError(400, "VALIDATION_ERROR", "This workspace requires an email to enroll")

    reused = _reusable_order(db, contact.id, course.id)
    if reused is not None:
        refreshed = _refresh_reused_order(db, config, gateway, reused, payment_policy)
        return reused, reused.enrollment

    _guard_reenrollment(db, contact.id, course.id, enrollment_policy)
    batch = resolve_batch(db, course, payload.batchId, enrollment_policy)
    error = eligibility_error(
        course, batch, enrollment_policy, _batch_counts(db, course.id)
    )
    if error is not None:
        raise error

    enrollment = None
    if enrollment_policy.get("allowUnpaidSeatHold"):
        enrollment = Enrollment(
            contact_id=contact.id,
            course_id=course.id,
            batch_id=batch.id if batch else None,
            status="active",
            source=payload.source,
        )
        db.add(enrollment)
        db.flush()
        tags.on_enrollment_changed(db, enrollment)

    order = Order(
        id=new_order_id(db),
        contact_id=contact.id,
        course_id=course.id,
        batch_id=batch.id if batch else None,
        enrollment_id=enrollment.id if enrollment else None,
        amount=course.price,
        currency=str(payment_policy["currency"]),
        status="pending",
        idempotency_key=idempotency_key,
    )
    create_link_for_order(
        db, gateway, order, course, contact, payment_policy, link_number=1
    )
    db.add(order)
    tags.on_order_changed(db, order)
    order_activity(db, order, "order.created", actor)
    if enrollment is not None:
        enrollment_created(db, enrollment, actor)
    db.commit()
    db.refresh(order)
    if enrollment is not None:
        db.refresh(enrollment)
    from kflow_api.services.background import dispatch
    from kflow_api.services.tag_sync import sync_contact_tags_task

    dispatch(sync_contact_tags_task, db, config, contact.id)
    return order, enrollment


def _reusable_order(db: Session, contact_id: str, course_id: str) -> Order | None:
    """Latest pending/failed order for this learner + course, if any."""
    return db.scalar(
        select(Order)
        .where(
            Order.contact_id == contact_id,
            Order.course_id == course_id,
            Order.status.in_(ACTIVE_ORDER_STATUSES),
        )
        .order_by(Order.created_at.desc(), Order.id)
        .limit(1)
    )


def _refresh_reused_order(db: Session, config: Settings, gateway, order: Order, policy: dict) -> None:
    """Regenerate a fresh link for a reused failed or expired pending order."""
    now = utcnow()
    expired = order.link_expires_at is not None and now > order.link_expires_at
    needs_link = order.status == "failed" or (order.status == "pending" and expired)
    if not needs_link:
        return
    from kflow_core import can_regenerate_link

    decision = can_regenerate_link(
        allowed=bool(policy["allowLinkRegeneration"]),
        regeneration_count=order.link_regeneration_count,
        max_regenerations=int(policy["maxLinkRegenerations"]),
    )
    if not decision.allowed:
        return
    from kflow_api.services.payments import regenerate_link

    regenerate_link(db, gateway, order, policy, config=config)


def _guard_reenrollment(db: Session, contact_id: str, course_id: str, policy: dict) -> None:
    """Duplicate/reenrollment rules for one contact + course."""
    active = db.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(
            Enrollment.contact_id == contact_id,
            Enrollment.course_id == course_id,
            Enrollment.status.in_(ACTIVE_ENROLLMENT_STATUSES),
        )
    )
    if (active or 0) > 0:
        if policy.get("oneActiveEnrollmentPerCourse"):
            raise ApiError(409, "ALREADY_ENROLLED", "This learner is already enrolled in this course")
        return  # several concurrent enrollments are allowed by policy
    dropped = db.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(
            Enrollment.contact_id == contact_id,
            Enrollment.course_id == course_id,
            Enrollment.status == "dropped",
        )
    )
    if (dropped or 0) > 0 and not policy.get("allowReenrollAfterDrop"):
        raise ApiError(409, "CONFLICT", "Re-enrollment after dropping is disabled for this workspace")


def existing_active_enrollment(db: Session, contact_id: str, course_id: str) -> Enrollment | None:
    """Return the newest enrollment that blocks another seat for this learner."""
    return db.scalar(
        select(Enrollment)
        .where(
            Enrollment.contact_id == contact_id,
            Enrollment.course_id == course_id,
            Enrollment.status.in_(ACTIVE_ENROLLMENT_STATUSES),
        )
        .order_by(Enrollment.enrolled_at.desc(), Enrollment.id)
        .limit(1)
    )


def ensure_paid_enrollment(db: Session, order: Order, actor: ActorRef | None = None) -> Enrollment:
    """Make sure a paid order has an enrollment behind it.

    Orders created with `allowUnpaidSeatHold=false` have no enrollment until
    payment arrives; the batch may also have filled while the learner paid, in
    which case the enrollment is created unassigned for an admin to place.
    """
    if order.enrollment_id:
        enrollment = db.get(Enrollment, order.enrollment_id)
        if enrollment is not None:
            if enrollment.status == "dropped":
                enrollment.status = "active"
            tags.on_enrollment_changed(db, enrollment)
            return enrollment
    batch = order.batch
    if batch is not None and batch.status != "enrolling":
        batch = None
    enrollment = Enrollment(
        contact_id=order.contact_id,
        course_id=order.course_id,
        batch_id=batch.id if batch else None,
        status="active",
        source="order",
    )
    db.add(enrollment)
    db.flush()
    tags.on_enrollment_changed(db, enrollment)
    order.enrollment_id = enrollment.id
    enrollment_created(db, enrollment, actor)
    return enrollment


def regenerate_for_order(db: Session, config: Settings, gateway, order: Order) -> Order:
    """Admin/agent entry to create a fresh payment link for an unpaid order."""
    _, payment_policy = policies(db, config)
    from kflow_api.services.payments import regenerate_link

    return regenerate_link(db, gateway, order, payment_policy, config=config)


def mark_order_paid(db: Session, config: Settings, order: Order, actor_id: str) -> Order:
    """Record an off-platform payment after an admin verified the transfer."""
    _, payment_policy = policies(db, config)
    if not payment_policy.get("allowManualMarkPaid"):
        raise ApiError(409, "CONFLICT", "Manual mark-paid is disabled in workspace settings")
    if order.status == "paid":
        return order
    if order.status != "pending":
        raise ApiError(409, "CONFLICT", "Only pending orders can be marked paid")
    order.status = "paid"
    order.paid_amount_minor = to_subunits(order.amount, order.currency)
    order.provider_payment_id = f"manual-{actor_id}"
    order.paid_at = utcnow()
    tags.on_order_changed(db, order)
    actor = actor_from_id(db, actor_id)
    ensure_paid_enrollment(db, order, actor)
    order_activity(db, order, "payment.paid", actor)
    db.commit()
    db.refresh(order)
    from kflow_api.services.background import dispatch
    from kflow_api.services.learner_messages import send_order_update_task
    from kflow_api.services.tag_sync import sync_contact_tags_task

    dispatch(sync_contact_tags_task, db, config, order.contact_id)
    dispatch(send_order_update_task, db, config, order.id, "paymentReceived")
    return order


def drop_row(
    db: Session,
    enrollment: Enrollment | None,
    order: Order | None,
    *,
    config: Settings | None = None,
    actor: ActorRef | None = None,
) -> None:
    """Human-only drop: releases the seat and closes a pending order."""
    if enrollment is not None and order is None:
        order = order_for_row(db, enrollment, None)
    if enrollment is not None and enrollment.status in ACTIVE_ENROLLMENT_STATUSES:
        record_activity(db, type="enrollment.dropped", summary="Learner enrollment dropped",
                        actor=actor, subject_type="enrollment", subject_id=enrollment.id,
                        meta={"contactId": enrollment.contact_id, "courseId": enrollment.course_id,
                              "batchId": enrollment.batch_id})
        enrollment.status = "dropped"
    if enrollment is not None:
        tags.on_enrollment_changed(db, enrollment)
    contact_id = (
        enrollment.contact_id
        if enrollment is not None
        else order.contact_id
        if order is not None
        else None
    )
    if order is not None and order.status in ("pending", "failed"):
        from kflow_api.services.payments import cancel_unpaid_order

        cancel_unpaid_order(db, order, actor=actor)
    db.commit()
    if contact_id is not None:
        from kflow_api.services.background import dispatch
        from kflow_api.services.tag_sync import sync_contact_tags_task

        if enrollment is not None:
            db.refresh(enrollment)
        dispatch(sync_contact_tags_task, db, config, contact_id)


def class_access_allowed(order: Order | None, enrollment_policy: dict) -> bool:
    """Whether this learner may attend live sessions right now."""
    # A recorded refund does not itself revoke a learner's seat. A team member
    # can drop the enrollment separately after checking for duplicate payment.
    if order is None or order.status in ("paid", "refunded", "partially_refunded"):
        return True
    return bool(enrollment_policy.get("allowClassAccessWithoutPayment"))


def row_target(db: Session, row_id: str) -> tuple[Enrollment | None, Order | None]:
    """Resolve an admin row id to its enrollment and/or order.

    Rows can be an enrollment (learner exists) or an order-only row (seat hold
    off, payment still pending), so every action accepts either id.
    """
    enrollment = db.get(Enrollment, row_id)
    if enrollment is not None:
        return enrollment, None
    order = db.get(Order, row_id)
    if order is None:
        raise ApiError(404, "NOT_FOUND", f"No enrollment or order with id {row_id}")
    return None, order


def order_for_row(db: Session, enrollment: Enrollment | None, order: Order | None) -> Order | None:
    if order is not None:
        return order
    if enrollment is None:
        return None
    return db.scalar(
        select(Order)
        .where(
            Order.contact_id == enrollment.contact_id,
            Order.course_id == enrollment.course_id,
        )
        .order_by(Order.created_at.desc(), Order.id)
        .limit(1)
    )
