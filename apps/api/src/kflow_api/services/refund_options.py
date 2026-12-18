"""Find a saved contact and paid orders for the refund intake form."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from kflow_core.phone import normalize_phone
from kflow_db import Enrollment, Order

from kflow_api.schemas.refunds import RefundCourseOption, RefundOptions, RefundOrderOption
from kflow_api.services.contacts import find_contact_by_phone


def refund_options(db: Session, phone: str) -> RefundOptions:
    canonical = normalize_phone(phone)
    contact = find_contact_by_phone(db, canonical)
    orders = []
    courses: dict[str, RefundCourseOption] = {}
    if contact:
        matches = db.scalars(
            select(Order)
            .options(selectinload(Order.course), selectinload(Order.enrollment))
            .where(Order.contact_id == contact.id, Order.status == "paid")
            .order_by(Order.paid_at.desc(), Order.created_at.desc())
            .limit(100)
        )
        for order in matches:
            # Older records may refer to a deleted/migrated course. Omit those
            # choices rather than failing the whole lookup for this contact.
            if order.course is None:
                continue
            orders.append(RefundOrderOption(
                id=order.id,
                courseId=order.course_id,
                courseTitle=order.course.title,
                amount=order.amount,
                paidAt=order.paid_at,
                progress=order.enrollment.progress if order.enrollment else None,
            ))
            courses[order.course_id] = RefundCourseOption(
                id=order.course_id, title=order.course.title,
                progress=order.enrollment.progress if order.enrollment else None,
            )
        enrollments = db.scalars(
            select(Enrollment)
            .options(selectinload(Enrollment.course))
            .where(Enrollment.contact_id == contact.id)
            .order_by(Enrollment.enrolled_at.desc())
        )
        for enrollment in enrollments:
            if enrollment.course is not None:
                courses.setdefault(enrollment.course_id, RefundCourseOption(
                    id=enrollment.course_id, title=enrollment.course.title,
                    progress=enrollment.progress,
                ))
    return RefundOptions(
        contactId=contact.id if contact else None,
        contactName=contact.name if contact else None,
        phone=canonical,
        orders=orders,
        courses=list(courses.values()),
    )
