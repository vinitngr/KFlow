from datetime import timedelta

from sqlalchemy import select
from kflow_db import Contact, Order, RefundRequest, RefundCommand, User, utcnow
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.refunds import ActorOut, AssessmentOut, CommandOut, NotificationOut, RefundList, RefundOut
from kflow_api.services.settings import get_workspace_settings, refund_policy_of


def refund_or_404(db, refund_id):
    row = db.get(RefundRequest, refund_id)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Refund not found")
    return row


def refund_out(db, row, config):
    return _refund_out(db, row, refund_policy_of(get_workspace_settings(db, config)))


def _refund_out(db, row, policy):
    def actor(user_id):
        user = db.get(User, user_id) if user_id else None
        return ActorOut(id=user.id, name=user.name) if user else None

    history = db.scalars(select(RefundCommand).where(RefundCommand.refund_id == row.id).order_by(RefundCommand.created_at))
    contact = db.get(Contact, row.contact_id) if row.contact_id else None
    order = db.get(Order, row.order_id) if row.order_id else None
    progress = order.enrollment.progress if order and order.enrollment else row.progress
    window_end = order.paid_at + timedelta(days=int(policy["windowDays"])) if order and order.paid_at else None
    processing_due = row.approved_at + timedelta(days=int(policy["processingDays"])) if row.approved_at else None
    return RefundOut(
        id=row.id, phone=row.phone, conversationPhone=row.conversation_phone,
        contactId=row.contact_id, contactName=contact.name if contact else None,
        kippsContactId=row.kipps_contact_id, contactMatch=row.contact_match,
        orderId=row.order_id, enrollmentId=order.enrollment_id if order else None,
        orderPaidAt=order.paid_at if order else None, refundWindowEndsAt=window_end,
        outsideRefundWindow=bool(row.status in ("AI_TRIAGE", "MANUAL_REVIEW", "IN_PROCESS") and window_end and row.created_at > window_end),
        progressLimit=int(policy["progressLimit"]),
        progressOverLimit=bool(row.status in ("AI_TRIAGE", "MANUAL_REVIEW", "IN_PROCESS") and progress is not None and progress > int(policy["progressLimit"])),
        processingDueAt=processing_due,
        processingOverdue=bool(row.status == "IN_PROCESS" and processing_due and utcnow() > processing_due),
        submittedOrder=row.submitted_order, courseId=row.course_id, courseTitle=row.course_title,
        reasonCode=row.reason_code, reason=row.reason, proof=row.proof, amount=row.amount, progress=progress,
        status=row.status, version=row.version, owner=actor(row.owner_id), createdBy=actor(row.created_by),
        reviewedBy=actor(row.reviewed_by), approvedBy=actor(row.approved_by), paidBy=actor(row.paid_by),
        claimedAt=row.claimed_at, reviewedAt=row.reviewed_at, approvedAt=row.approved_at, paidAt=row.paid_at,
        identityVerified=row.identity_verified, proofVerified=row.proof_verified,
        settlementReference=row.settlement_reference, decisionNote=row.decision_note,
        assessment=AssessmentOut(**row.checks), notification=NotificationOut(**row.notification),
        history=[CommandOut(action=c.action, actorId=c.actor_id, actorName=c.actor_name, note=c.note, createdAt=c.created_at) for c in history],
        createdAt=row.created_at, updatedAt=row.updated_at,
    )


def list_refunds(db, config):
    # The board is an operations inbox: the most recently acted-on claim must
    # rise to the top even when its original request is older.
    rows = db.scalars(select(RefundRequest).order_by(RefundRequest.updated_at.desc(), RefundRequest.id.desc()))
    policy = refund_policy_of(get_workspace_settings(db, config))
    return RefundList(refunds=[_refund_out(db, row, policy) for row in rows])
