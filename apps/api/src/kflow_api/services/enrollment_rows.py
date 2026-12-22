"""Admin enrollment-row serialization.

Assembles the mixed rows the Enrollments view shows: enrollment rows with
their order, order-only rows (seat hold disabled), and manual rows without an
order. Payment state, overdue flags, and action capabilities are computed here
so routes stay thin.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_core import grace_ends_at, is_overdue, order_expires_at
from kflow_db import Contact, Course, CourseBatch, Enrollment, Order, utcnow

from kflow_api.schemas.payments import (
    EnrollmentCounts,
    EnrollmentRowActions,
    EnrollmentRowOut,
    OrderOut,
)
from kflow_api.services.enrollments import class_access_allowed, order_for_row
from kflow_api.services.payments import sweep_orders
from kflow_api.services.settings import (
    enrollment_policy_of,
    get_workspace_settings,
    payment_policy_of,
)


def order_out(order: Order, policy: dict) -> OrderOut:
    now = utcnow()
    overdue = is_overdue(
        now,
        link_expires_at=order.link_expires_at,
        created_at=order.created_at,
        expiry_minutes=int(policy["paymentLinkExpiryMinutes"]),
        grace_days=int(policy["paymentGraceDays"]),
    )
    grace = grace_ends_at(
        link_expires_at=order.link_expires_at,
        created_at=order.created_at,
        expiry_minutes=int(policy["paymentLinkExpiryMinutes"]),
        grace_days=int(policy["paymentGraceDays"]),
    )
    paid_amount = (
        order.paid_amount_minor / 100 if order.paid_amount_minor is not None else None
    )
    return OrderOut(
        id=order.id,
        status=order.status,
        amount=order.amount,
        currency=order.currency,
        provider=order.provider,
        paymentUrl=order.payment_url if order.status == "pending" else None,
        linkExpiresAt=order.link_expires_at,
        linkRegenerations=order.link_regeneration_count,
        paidAmount=paid_amount,
        paidAt=order.paid_at,
        overdue=overdue and order.status == "pending",
        graceEndsAt=grace,
        expiresAt=order_expires_at(order.created_at, int(policy["expireUnpaidOrdersAfterDays"]))
        if order.status == "pending"
        else None,
    )


def _row_out(
    db: Session,
    *,
    row_id: str,
    kind: str,
    contact: Contact,
    course: Course,
    batch: CourseBatch | None,
    order: Order | None,
    enrollment: Enrollment | None,
    enrollment_policy: dict,
    payment_policy: dict,
) -> EnrollmentRowOut:
    return EnrollmentRowOut(
        id=row_id,
        kind=kind,  # type: ignore[arg-type]
        name=contact.name,
        phone=contact.phone,
        email=contact.email,
        courseId=course.id,
        courseTitle=course.title,
        price=course.price,
        batchId=batch.id if batch else None,
        batchName=batch.name if batch else None,
        enrolledAt=enrollment.enrolled_at if enrollment else order.created_at,
        progress=enrollment.progress if enrollment else 0,
        status=enrollment.status if enrollment else (order.status if order else "unknown"),
        source=enrollment.source if enrollment else "order",
        order=order_out(order, payment_policy) if order else None,
        classAccess=(enrollment is None or enrollment.status != "dropped") and class_access_allowed(order, enrollment_policy),
        actions=EnrollmentRowActions(
            canRegenerateLink=(
                order is not None
                and order.status in ("pending", "failed")
                and bool(payment_policy["allowLinkRegeneration"])
                and (
                    int(payment_policy["maxLinkRegenerations"]) == 0
                    or order.link_regeneration_count < int(payment_policy["maxLinkRegenerations"])
                )
            ),
            canMarkPaid=(
                order is not None
                and order.status == "pending"
                and bool(payment_policy["allowManualMarkPaid"])
            ),
            canDrop=(
                (enrollment is not None and enrollment.status in ("active", "stalled"))
                or (order is not None and order.status in ("pending", "failed"))
            ),
            hasPaymentLink=bool(order and order.payment_url and order.status == "pending"),
        ),
    )


def enrollment_rows(db: Session, config) -> tuple[list[EnrollmentRowOut], EnrollmentCounts]:
    """Sweep lazily, then serialize every enrollment + orphan order row."""
    ws = get_workspace_settings(db, config)
    sweep_orders(db, ws, config)
    enrollment_policy = enrollment_policy_of(ws)
    payment_policy = payment_policy_of(ws)

    enrollments = list(
        db.scalars(
            select(Enrollment).order_by(Enrollment.enrolled_at.desc(), Enrollment.id)
        )
    )
    contacts = {
        contact.id: contact
        for contact in db.scalars(select(Contact).where(Contact.id.in_({e.contact_id for e in enrollments})))
    } if enrollments else {}
    courses = {
        course.id: course
        for course in db.scalars(select(Course).where(Course.id.in_({e.course_id for e in enrollments})))
    } if enrollments else {}
    batches = {
        batch.id: batch
        for batch in db.scalars(select(CourseBatch).where(CourseBatch.id.in_({e.batch_id for e in enrollments if e.batch_id})))
    } if any(e.batch_id for e in enrollments) else {}

    rows: list[EnrollmentRowOut] = []
    for enrollment in enrollments:
        contact = contacts.get(enrollment.contact_id)
        course = courses.get(enrollment.course_id)
        if contact is None or course is None:
            continue
        order = order_for_row(db, enrollment, None)
        rows.append(
            _row_out(
                db,
                row_id=enrollment.id,
                kind="enrollment",
                contact=contact,
                course=course,
                batch=batches.get(enrollment.batch_id) if enrollment.batch_id else None,
                order=order,
                enrollment=enrollment,
                enrollment_policy=enrollment_policy,
                payment_policy=payment_policy,
            )
        )

    # Orders without an enrollment (seat hold off) still need a row while the
    # payment is outstanding, so the team can see who has a link in hand.
    orphan_orders = list(
        db.scalars(
            select(Order)
            .where(Order.enrollment_id.is_(None))
            .order_by(Order.created_at.desc(), Order.id)
        )
    )
    for order in orphan_orders:
        contact = db.get(Contact, order.contact_id)
        course = db.get(Course, order.course_id)
        if contact is None or course is None:
            continue
        batch = db.get(CourseBatch, order.batch_id) if order.batch_id else None
        rows.append(
            _row_out(
                db,
                row_id=order.id,
                kind="order",
                contact=contact,
                course=course,
                batch=batch,
                order=order,
                enrollment=None,
                enrollment_policy=enrollment_policy,
                payment_policy=payment_policy,
            )
        )

    counts = EnrollmentCounts(
        total=len(rows),
        paid=sum(1 for row in rows if row.order and row.order.status == "paid"),
        awaiting=sum(
            1
            for row in rows
            if row.order and row.order.status == "pending" and not row.order.overdue
        ),
        overdue=sum(1 for row in rows if row.order and row.order.status == "pending" and row.order.overdue),
        dropped=sum(1 for row in rows if row.kind == "enrollment" and row.status == "dropped"),
    )
    return rows, counts


def single_row(db: Session, config, enrollment: Enrollment) -> EnrollmentRowOut:
    """Serialize one enrollment (used after an action to refresh the row)."""
    ws = get_workspace_settings(db, config)
    enrollment_policy = enrollment_policy_of(ws)
    payment_policy = payment_policy_of(ws)
    contact = db.get(Contact, enrollment.contact_id)
    course = db.get(Course, enrollment.course_id)
    if contact is None or course is None:
        from kflow_api.plugins.errors import ApiError

        raise ApiError(404, "NOT_FOUND", "The enrollment's contact or course is missing")
    batch = db.get(CourseBatch, enrollment.batch_id) if enrollment.batch_id else None
    return _row_out(
        db,
        row_id=enrollment.id,
        kind="enrollment",
        contact=contact,
        course=course,
        batch=batch,
        order=order_for_row(db, enrollment, None),
        enrollment=enrollment,
        enrollment_policy=enrollment_policy,
        payment_policy=payment_policy,
    )
