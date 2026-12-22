"""Versioned, ownership-checked commands. Settlement records an external payment."""
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from kflow_db import RefundCommand, RefundRequest, utcnow
from kflow_core.refunds import allowed_transition

from kflow_api.plugins.errors import ApiError
from kflow_api.services.refund_intake import digest
from kflow_api.services.refund_queries import refund_or_404
from kflow_api.services.refund_evidence import assess, attach_order, match_order, settlement_order
from kflow_api.services.refund_effects import after_refund_commit, notification_intent, update_refund_tags
from kflow_api.services.team import normalize_role, ROLE_ADMIN, ROLE_OWNER
from kflow_api.services.activity import actor_from_user, record_activity


def _require_admin(actor):
    if normalize_role(actor.role) not in (ROLE_ADMIN, ROLE_OWNER):
        raise ApiError(403, "FORBIDDEN", "An admin must approve, decline, reopen, or record settlement")


def apply_refund_action(db, config, refund_id, payload, actor):
    row = refund_or_404(db, refund_id)
    request_hash = digest([actor.id, payload.model_dump(exclude={"idempotencyKey"})])
    previous = db.scalar(select(RefundCommand).where(
        RefundCommand.refund_id == row.id, RefundCommand.idempotency_key == payload.idempotencyKey))
    if previous:
        if previous.request_hash != request_hash:
            raise ApiError(409, "CONFLICT", "Idempotency key already used for a different command")
        return row
    # Compare-and-swap gives claims and transitions one winner, including
    # across API workers. A stale client cannot overwrite another reviewer.
    result = db.execute(update(RefundRequest).where(
        RefundRequest.id == row.id, RefundRequest.version == payload.version,
    ).values(version=RefundRequest.version + 1), execution_options={"synchronize_session": False})
    if result.rowcount != 1:
        db.rollback()
        raise ApiError(409, "CONFLICT", "This refund changed. Refresh before acting again.")
    db.refresh(row)
    old_status = row.status
    try:
        _apply(db, config, row, payload, actor)
        row.updated_at = utcnow()
        update_refund_tags(db, row)
        notification_event = {
            "approve": "refundApproved", "reject": "refundRejected",
        }.get(payload.action) if row.status != old_status else None
        if notification_event:
            notification_intent(db, config, row, event=notification_event)
        db.add(RefundCommand(refund_id=row.id, idempotency_key=payload.idempotencyKey,
                             request_hash=request_hash, actor_id=actor.id, actor_name=actor.name,
                             action=payload.action, note=payload.note))
        event_type = {
            "claim": "refund.claimed", "release": "refund.released", "verify": "refund.verified",
            "approve": "refund.approved", "reject": "refund.declined",
            "settle": "refund.completed", "review": "refund.review_requested",
        }[payload.action]
        # Every accepted command is auditable, including re-claims and
        # verification actions that leave the workflow status unchanged.
        record_activity(
            db, type=event_type, summary=f"Refund {payload.action} recorded",
            actor=actor_from_user(actor), subject_type="refund", subject_id=row.id,
            subject_label=row.course_title,
            meta={"status": row.status, "previousStatus": old_status,
                  "action": payload.action, "amount": row.amount if payload.action == "approve" else None,
                  "reasonCode": row.reason_code},
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Order or settlement reference already used; refresh the refund") from None
    except Exception:
        db.rollback()
        raise
    after_refund_commit(db, config, row, notification_event=notification_event)
    return row


def _apply(db, config, row, payload, actor):
    action = payload.action
    if action == "claim":
        if row.status == "COMPLETED":
            raise ApiError(409, "CONFLICT", "Settled refunds are read-only")
        if row.owner_id and row.owner_id != actor.id:
            raise ApiError(409, "CONFLICT", "Another team member owns this review")
        row.owner_id, row.claimed_at = actor.id, utcnow()
        return
    if action == "release":
        if row.owner_id != actor.id:
            _require_admin(actor)
            if not payload.note:
                raise ApiError(422, "VALIDATION_ERROR", "Explain why you are releasing another member's claim")
        row.owner_id, row.claimed_at = None, None
        return
    if row.owner_id != actor.id:
        raise ApiError(409, "CONFLICT", "Claim this refund before changing it")
    if not allowed_transition(row.status, action):
        raise ApiError(409, "CONFLICT", "This action is not allowed in the current refund stage")
    if action == "verify":
        if not payload.note:
            raise ApiError(422, "VALIDATION_ERROR", "Record how identity and payment evidence were checked")
        if payload.orderId:
            order = match_order(db, row.phone, payload.orderId, None)
            if order is None:
                raise ApiError(422, "VALIDATION_ERROR", "Order must belong to the refund phone")
            attach_order(db, row, order)
        row.identity_verified, row.proof_verified = payload.identityVerified, payload.proofVerified
        row.reviewed_by, row.reviewed_at = actor.id, utcnow()
        assessment = assess(db, config, row)
        row.status = "AI_TRIAGE" if all(c.passed for c in assessment.checks) and assessment.score >= assessment.threshold else "MANUAL_REVIEW"
        return
    _require_admin(actor)
    if action == "approve":
        order = settlement_order(db, row)
        if not row.identity_verified or not row.reviewed_by:
            raise ApiError(422, "VALIDATION_ERROR", "Verify claimant ownership before approval")
        assessment = assess(db, config, row)
        if not all(c.passed for c in assessment.checks) or assessment.score < assessment.threshold:
            if not payload.note:
                raise ApiError(422, "VALIDATION_ERROR", "Explain the policy exception before approving")
        amount = payload.amount if payload.amount is not None else order.amount
        if amount > order.amount or (order.paid_amount_minor is not None and amount * 100 > order.paid_amount_minor):
            raise ApiError(422, "VALIDATION_ERROR", "Refund cannot exceed the captured payment")
        if amount <= 0 or (amount != order.amount and not assessment.policy["allowPartialRefunds"]):
            raise ApiError(422, "VALIDATION_ERROR", "Partial refunds are disabled, or amount is invalid")
        row.amount, row.status = amount, "IN_PROCESS"
        row.approved_by, row.approved_at = actor.id, utcnow()
    elif action == "settle":
        order = settlement_order(db, row)
        if not payload.settlementReference or not payload.note:
            raise ApiError(422, "VALIDATION_ERROR", "Provide the external settlement reference and verification note")
        row.settlement_reference = payload.settlementReference
        row.paid_by, row.paid_at = actor.id, utcnow()
        row.status = "COMPLETED"
        row.owner_id, row.claimed_at = None, None
        order.status = "refunded" if row.amount == order.amount else "partially_refunded"
        # No gateway refund is executed here. The operator verifies external
        # settlement. Enrollment access is deliberately a separate decision.
    elif action == "reject":
        if not payload.note:
            raise ApiError(422, "VALIDATION_ERROR", "Provide a learner-facing reason for declining")
        row.status, row.decision_note = "DECLINED", payload.note
        row.reviewed_by, row.reviewed_at = actor.id, utcnow()
        row.owner_id, row.claimed_at = None, None
    elif action == "review":
        if not payload.note:
            raise ApiError(422, "VALIDATION_ERROR", "Explain why this refund needs another review")
        row.status = "MANUAL_REVIEW"
        row.decision_note = payload.note
        row.approved_by, row.approved_at = None, None
        row.identity_verified, row.proof_verified = False, False
        assess(db, config, row)
