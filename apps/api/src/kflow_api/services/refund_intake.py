"""Persist refund intake, including unmatched claims for human investigation."""
import hashlib
import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from kflow_core.phone import normalize_phone
from kflow_db import RefundCommand, RefundRequest

from kflow_api.plugins.errors import ApiError
from kflow_api.services.refund_evidence import assess, attach_order, match_contact, match_order
from kflow_api.services.refund_effects import after_refund_commit, notification_intent, update_refund_tags
from kflow_api.services.activity import KIPPS_ACTOR, actor_from_user, record_activity


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


@dataclass(frozen=True)
class RefundIntakeResult:
    """Persisted claim plus whether this call created a new row."""
    row: RefundRequest
    created: bool


def intake_refund(db, config, payload, *, actor=None, conversation_phone=None) -> RefundIntakeResult:
    conversation = normalize_phone(conversation_phone or payload.phone)
    if conversation_phone and conversation != payload.phone:
        raise ApiError(403, "FORBIDDEN", "Phone does not match conversation context")
    phone = payload.refundPhone or payload.phone
    scope = actor.id if actor else f"tool:{conversation}"
    key = digest([scope, payload.idempotencyKey])
    request_hash = digest(payload.model_dump(exclude={"idempotencyKey"}))
    previous = db.scalar(select(RefundRequest).where(RefundRequest.idempotency_key == key))
    if previous:
        if previous.request_hash != request_hash:
            raise ApiError(409, "CONFLICT", "Idempotency key was already used for a different request")
        return RefundIntakeResult(previous, False)
    if not (payload.orderId or payload.courseId or payload.courseTitle):
        raise ApiError(422, "VALIDATION_ERROR", "Provide the course name, course ID, or order reference")
    order = match_order(db, phone, payload.orderId, payload.courseId, payload.courseTitle)
    intake_key = digest([conversation, phone, payload.orderId, payload.courseId, (payload.courseTitle or "").casefold()])
    previous = db.scalar(select(RefundRequest).where(RefundRequest.intake_key == intake_key))
    if order:
        previous = db.scalar(select(RefundRequest).where(RefundRequest.order_key == order.id)) or previous
    if previous:
        return RefundIntakeResult(previous, False)
    # Settings may seed and commit on first access; do it before contact lookup
    # so a newly linked contact and its refund remain one transaction.
    from kflow_api.services.settings import get_workspace_settings
    get_workspace_settings(db, config)
    local, remote_id, match = match_contact(db, config, phone)
    course_title = (payload.courseTitle or "").strip() or "Unverified course"
    if payload.courseId and course_title == "Unverified course":
        from kflow_db import Course
        course = db.get(Course, payload.courseId)
        if course is not None:
            course_title = course.title
    row = RefundRequest(
        phone=phone, conversation_phone=conversation, contact_id=local.id if local else None,
        kipps_contact_id=remote_id, contact_match=match, submitted_order=payload.orderId,
        course_id=payload.courseId, course_title=course_title,
        reason_code=payload.reasonCode, reason=payload.reason, proof=payload.proof,
        idempotency_key=key, request_hash=request_hash, intake_key=intake_key,
        created_by=actor.id if actor else None, identity_verified=False, proof_verified=False,
    )
    try:
        db.add(row)
        db.flush()
        if order:
            attach_order(db, row, order)
        assess(db, config, row)
        notification_intent(db, config, row, event="refundReceived")
        update_refund_tags(db, row)
        record_activity(
            db, type="refund.created", summary="Refund request received",
            actor=actor_from_user(actor) if actor else KIPPS_ACTOR,
            subject_type="refund", subject_id=row.id, subject_label=row.course_title,
            meta={"status": row.status, "reasonCode": row.reason_code,
                  "orderId": row.order_id, "courseId": row.course_id},
        )
        db.add(RefundCommand(refund_id=row.id, idempotency_key=key, request_hash=request_hash,
                             actor_id=actor.id if actor else None, actor_name=actor.name if actor else "Kipps intake",
                             action="created", note="Claim received; identity and payment proof require review."))
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(RefundRequest).where(RefundRequest.intake_key == intake_key))
        if existing is None and order:
            existing = db.scalar(select(RefundRequest).where(RefundRequest.order_key == order.id))
        if existing is not None:
            return RefundIntakeResult(existing, False)
        raise ApiError(409, "CONFLICT", "Concurrent refund request; refresh and retry") from None
    after_refund_commit(db, config, row, notification_event="refundReceived")
    return RefundIntakeResult(row, True)


def create_refund(db, config, payload, *, actor=None, conversation_phone=None):
    """Existing callers only need the row; tools also need `created`."""
    return intake_refund(db, config, payload, actor=actor, conversation_phone=conversation_phone).row
