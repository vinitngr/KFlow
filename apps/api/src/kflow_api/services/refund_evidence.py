"""Order evidence and advisory assessments; no learner claims become verified facts."""
import logging
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session
from kflow_db import Contact, Order, RefundRequest, utcnow
from kflow_core.refunds import refund_checks
from kflow_kipps_client import KippsError

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.refunds import AssessmentOut, CheckOut
from kflow_api.services.contacts import find_contact_by_phone
from kflow_api.services.contact_sync import client_for
from kflow_api.services.settings import get_workspace_settings, refund_policy_of

logger = logging.getLogger("kflow.refunds")


def match_contact(db, config, phone: str):
    local = find_contact_by_phone(db, phone)
    client = client_for(config)
    if client is None:
        return local, None, "unavailable"
    try:
        remote = client.contacts.find_by_phone(phone)
        if remote and local is None:
            # Link a known Kipps contact locally for review without treating
            # its existence as proof that the claimant owns it.
            local = Contact(name=f"Lead {phone[-4:]}", phone=phone, source="chat",
                            kipps_contact_id=str(remote.id), kipps_synced_at=utcnow())
            db.add(local)
            db.flush()
        return local, str(remote.id) if remote else None, "matched" if remote else "not_found"
    except KippsError as exc:
        logger.warning("Refund contact lookup failed", extra={"error_type": type(exc).__name__})
        return local, None, "lookup_failed"


def match_order(
    db: Session,
    phone: str,
    order_id: str | None,
    course_id: str | None,
    course_title: str | None = None,
) -> Order | None:
    contact = find_contact_by_phone(db, phone)
    if contact is None:
        return None
    query = select(Order).where(Order.contact_id == contact.id)
    if order_id:
        query = query.where(Order.id == order_id)
    elif course_id:
        query = query.where(Order.course_id == course_id, Order.status == "paid")
    elif course_title and course_title.strip():
        from sqlalchemy import func
        from kflow_db import Course

        title = course_title.strip().casefold()
        query = query.join(Course, Order.course_id == Course.id).where(
            Order.status == "paid",
            func.lower(func.trim(Course.title)) == title,
        )
    else:
        return None
    query = query.order_by(Order.created_at.desc(), Order.id.desc())
    # If multiple paid orders match the same course, use the most recent one.
    return db.scalar(query.limit(1))


def attach_order(db: Session, row: RefundRequest, order: Order) -> None:
    duplicate = db.scalar(select(RefundRequest).where(RefundRequest.order_key == order.id, RefundRequest.id != row.id))
    if duplicate:
        raise ApiError(409, "CONFLICT", f"This order already has refund {duplicate.id}")
    row.order_id = row.order_key = order.id
    row.contact_id = order.contact_id
    row.course_id = order.course_id
    # Keep the claim's course label if the course row was deleted after the
    # purchase; the paid order still proves the amount and payment date.
    row.course_title = order.course.title if order.course is not None else row.course_title
    row.amount = order.amount
    row.progress = order.enrollment.progress if order.enrollment else None


def assess(db: Session, config, row: RefundRequest) -> AssessmentOut:
    policy = refund_policy_of(get_workspace_settings(db, config))
    order = db.get(Order, row.order_id) if row.order_id else None
    progress = order.enrollment.progress if order and order.enrollment else None
    row.progress = progress
    checks = refund_checks(
        now=utcnow(), paid_at=order.paid_at if order else None, progress=progress,
        amount=row.amount, paid=bool(order and order.status == "paid"),
        identity_verified=row.identity_verified, proof_verified=row.proof_verified,
        window_days=int(policy["windowDays"]), progress_limit=int(policy["progressLimit"]),
        high_value=int(policy["highValue"]), require_proof=bool(policy["requireProof"]),
    )
    result = AssessmentOut(score=round(100 * sum(c.passed for c in checks) / len(checks)),
                           threshold=int(policy["autoThreshold"]),
                           checks=[CheckOut(**asdict(c)) for c in checks], policy=policy)
    row.checks = result.model_dump()
    return result


def settlement_order(db: Session, row: RefundRequest) -> Order:
    order = db.get(Order, row.order_id) if row.order_id else None
    if order is None or order.status != "paid":
        raise ApiError(409, "CONFLICT", "A matching paid order is required")
    return order
