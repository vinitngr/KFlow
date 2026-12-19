"""Read only lookup of records linked to the conversation phone."""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_core import normalize_phone
from kflow_db import Contact, Course, CourseBatch, DemoJoiner, Enrollment, Order, RefundRequest, utcnow
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.tool_learner_context import (
    LearnerCourseMatch, LearnerDemo, LearnerEnrollment, LearnerPayment,
    LearnerRefund, ToolLearnerContextRequest, ToolLearnerContextResponse,
)
from kflow_api.services.contacts import phone_candidates
from kflow_api.services.tool_payments import tool_phone

HISTORY_LIMIT = 5


def _refund_next_step(status: str) -> str:
    return {
        "AI_TRIAGE": "Your request is being reviewed.",
        "MANUAL_REVIEW": "The team is reviewing your request.",
        "IN_PROCESS": "The refund is being processed; settlement is not yet confirmed.",
        "COMPLETED": "The refund is marked completed; contact the team if it has not arrived.",
        "DECLINED": "Contact the team if you want the decision reviewed.",
    }.get(status, "Ask the team for the current status.")


def _schedule(batch: CourseBatch | None) -> str | None:
    if batch is None:
        return None
    parts = [str(batch.start_date) if batch.start_date else "", str(batch.end_date) if batch.end_date else ""]
    dates = " to ".join(part for part in parts if part)
    time = batch.start_time or ""
    return ", ".join(part for part in (dates, time) if part) or None


def _own_rows(db: Session, phone: str):
    candidates = phone_candidates(phone)
    contacts = list(db.scalars(select(Contact).where(Contact.phone.in_(candidates))))
    contact_ids = [row.id for row in contacts]
    enrollments = list(db.scalars(select(Enrollment).where(Enrollment.contact_id.in_(contact_ids)))) if contact_ids else []
    orders = list(db.scalars(select(Order).where(Order.contact_id.in_(contact_ids)))) if contact_ids else []
    demos = list(db.scalars(select(DemoJoiner).where(DemoJoiner.phone.in_(candidates))))
    # Refund ownership is the originating conversation, never the phone supplied
    # inside the claim or the contact attached during later review.
    refunds = list(db.scalars(select(RefundRequest).where(RefundRequest.conversation_phone.in_(candidates))))
    return enrollments, orders, demos, refunds


def get_learner_context(
    db: Session, payload: ToolLearnerContextRequest, header_phone: str | None,
) -> ToolLearnerContextResponse:
    phone = normalize_phone(tool_phone(header_phone, payload.phone))
    if not phone.startswith("+") or not phone[1:].isdigit() or not 7 <= len(phone[1:]) <= 15:
        raise ApiError(400, "VALIDATION_ERROR", "Provide a valid conversation phone number")

    enrollments, orders, demos, refunds = _own_rows(db, phone)
    by_enrollment = defaultdict(list)
    by_order = defaultdict(list)
    by_demo = defaultdict(list)
    by_refund = defaultdict(list)
    for row in enrollments:
        by_enrollment[row.course_id].append(row)
    for row in orders:
        by_order[row.course_id].append(row)
    for row in demos:
        by_demo[row.course_id].append(row)
    owned_orders = {row.id: row for row in orders}
    for row in refunds:
        course_id = owned_orders[row.order_id].course_id if row.order_id in owned_orders else row.course_id
        if course_id:
            by_refund[course_id].append(row)

    ids = set(by_enrollment) | set(by_order) | set(by_demo) | set(by_refund)
    if payload.courseId:
        ids &= {payload.courseId}
    courses = list(db.scalars(select(Course).where(Course.id.in_(ids)))) if ids else []
    if payload.query:
        terms = payload.query.casefold().split()
        courses = [row for row in courses if all(term in f"{row.title} {row.category}".casefold() for term in terms)]
    courses.sort(key=lambda row: (row.title.casefold(), row.id))
    has_more = len(courses) > payload.limit
    courses = courses[:payload.limit]
    batch_ids = {
        batch_id for course in courses for batch_id in (
            [row.batch_id for row in by_enrollment[course.id]]
            + [row.preferred_batch_id for row in by_demo[course.id]]
        ) if batch_id
    }
    batches = {row.id: row for row in db.scalars(select(CourseBatch).where(CourseBatch.id.in_(batch_ids)))} if batch_ids else {}
    matches = []
    for course in courses:
        es = sorted(by_enrollment[course.id], key=lambda row: (row.enrolled_at, row.id), reverse=True)
        ds = sorted(by_demo[course.id], key=lambda row: (row.requested_at, row.id), reverse=True)
        ps = sorted(by_order[course.id], key=lambda row: (row.created_at, row.id), reverse=True)
        rs = sorted(by_refund[course.id], key=lambda row: (row.created_at, row.id), reverse=True)
        labels = []
        if es:
            labels.append(f"enrollment: {es[0].status}")
        if ds:
            labels.append(f"demo: {ds[0].status}")
        if ps:
            labels.append(f"payment: {ps[0].status}")
        if rs:
            labels.append(f"refund: {rs[0].status}")
        match = LearnerCourseMatch(
            courseId=course.id, courseTitle=course.title,
            statusSummary="; ".join(labels), enrollmentCount=len(es), demoCount=len(ds),
            paymentCount=len(ps), refundCount=len(rs),
        )
        if payload.section in ("courses", "all"):
            match.enrollments = [LearnerEnrollment(
                enrollmentId=row.id, status=row.status, batchId=row.batch_id,
                batchName=batches[row.batch_id].name if row.batch_id in batches else None,
                schedule=_schedule(batches.get(row.batch_id)),
                timezone=batches[row.batch_id].timezone if row.batch_id in batches else None,
                progress=row.progress,
            ) for row in es[:HISTORY_LIMIT]]
            match.hasMoreEnrollments = len(es) > HISTORY_LIMIT
        if payload.section in ("demos", "all"):
            match.demos = [LearnerDemo(
                registrationId=row.id, status=row.status,
                preferredBatchId=row.preferred_batch_id,
                preferredBatchName=batches[row.preferred_batch_id].name if row.preferred_batch_id in batches else None,
                nextSession=course.demo_next_session,
                attendanceCount=sum(item.get("attended") is True for item in (row.history or []) if isinstance(item, dict)),
                allowanceRemaining=(max(0, course.demo_max_per_learner - sum(item.get("attended") is True for item in (row.history or []) if isinstance(item, dict))) if course.demo_max_per_learner > 0 else None),
            ) for row in ds[:HISTORY_LIMIT]]
            match.hasMoreDemos = len(ds) > HISTORY_LIMIT
        if payload.section in ("payments", "all"):
            match.payments = [LearnerPayment(
                orderId=row.id, status=row.status, amount=row.amount,
                currency=row.currency, paidAt=row.paid_at,
            ) for row in ps[:HISTORY_LIMIT]]
            match.hasMorePayments = len(ps) > HISTORY_LIMIT
        if payload.section in ("refunds", "all"):
            match.refunds = [LearnerRefund(
                refundId=row.id, orderId=row.order_id if row.order_id in owned_orders else None,
                status=row.status, amount=row.amount if row.order_id in owned_orders else None,
                currency=owned_orders[row.order_id].currency if row.order_id in owned_orders else None,
                submittedAt=row.created_at, updatedAt=row.updated_at,
                nextStep=_refund_next_step(row.status),
            ) for row in rs[:HISTORY_LIMIT]]
            match.hasMoreRefunds = len(rs) > HISTORY_LIMIT
        matches.append(match)
    return ToolLearnerContextResponse(
        found=bool(matches), matches=matches, hasMore=has_more, asOf=utcnow(),
        summary=(f"Found {len(matches)} matching course record(s) for this conversation."
                 if matches else "No matching stored course records for this conversation."),
    )
