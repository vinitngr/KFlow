from sqlalchemy import select
from kflow_db import Contact, RefundRequest, RefundCommand, User
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.refunds import ActorOut, AssessmentOut, CommandOut, NotificationOut, RefundList, RefundOut


def refund_or_404(db, refund_id):
    row = db.get(RefundRequest, refund_id)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Refund not found")
    return row


def refund_out(db, row):
    def actor(user_id):
        user = db.get(User, user_id) if user_id else None
        return ActorOut(id=user.id, name=user.name) if user else None

    history = db.scalars(select(RefundCommand).where(RefundCommand.refund_id == row.id).order_by(RefundCommand.created_at))
    contact = db.get(Contact, row.contact_id) if row.contact_id else None
    return RefundOut(
        id=row.id, phone=row.phone, conversationPhone=row.conversation_phone,
        contactId=row.contact_id, contactName=contact.name if contact else None,
        kippsContactId=row.kipps_contact_id, contactMatch=row.contact_match,
        orderId=row.order_id, submittedOrder=row.submitted_order, courseId=row.course_id, courseTitle=row.course_title,
        reasonCode=row.reason_code, reason=row.reason, proof=row.proof, amount=row.amount, progress=row.progress,
        status=row.status, version=row.version, owner=actor(row.owner_id), createdBy=actor(row.created_by),
        reviewedBy=actor(row.reviewed_by), approvedBy=actor(row.approved_by), paidBy=actor(row.paid_by),
        claimedAt=row.claimed_at, reviewedAt=row.reviewed_at, approvedAt=row.approved_at, paidAt=row.paid_at,
        identityVerified=row.identity_verified, proofVerified=row.proof_verified,
        settlementReference=row.settlement_reference, decisionNote=row.decision_note,
        assessment=AssessmentOut(**row.checks), notification=NotificationOut(**row.notification),
        history=[CommandOut(action=c.action, actorId=c.actor_id, actorName=c.actor_name, note=c.note, createdAt=c.created_at) for c in history],
        createdAt=row.created_at, updatedAt=row.updated_at,
    )


def list_refunds(db):
    rows = db.scalars(select(RefundRequest).order_by(RefundRequest.created_at.desc()))
    return RefundList(refunds=[refund_out(db, row) for row in rows])
