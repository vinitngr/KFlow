"""Derived refund tags and learner notification delivery."""
import logging

from kflow_core import tag_slug
from kflow_db import Contact
from kflow_kipps_client.messages import notification_template_name

from kflow_api.schemas.refunds import NotificationOut
from kflow_api.services.settings import get_workspace_settings, notifications_of
from kflow_api.services.tags import _sync_source_assignments, ensure_tag, remove_assignment

logger = logging.getLogger("kflow.refunds")

ACTIVE_REFUND_STATUSES = {"AI_TRIAGE", "MANUAL_REVIEW", "IN_PROCESS"}
REFUND_TAG_SLUG = "refund-request"
REFUND_TAG_NAME = "Refund Request"


def _refund_course_slug(course_id: str) -> str:
    return tag_slug(f"refund-{course_id}")


def _refund_course_name(course_title: str) -> str:
    return f"Refund: {(course_title or 'Course').strip()}"


def update_refund_tags(db, row):
    """Reconcile one refund's derived tags.

    Only active (unresolved) refunds contribute tags: one generic
    `refund` tag and one course-reference tag. Resolved/declined refunds
    contribute nothing, so tags disappear automatically when no active
    refund remains.
    """
    desired = []
    if row.contact_id and row.identity_verified and row.status in ACTIVE_REFUND_STATUSES:
        desired.append(ensure_tag(db, slug=REFUND_TAG_SLUG, name=REFUND_TAG_NAME, type="refund"))
        if row.course_id:
            desired.append(
                ensure_tag(
                    db,
                    slug=_refund_course_slug(row.course_id),
                    name=_refund_course_name(row.course_title),
                    type="refund",
                )
            )

    if row.contact_id:
        _sync_source_assignments(
            db,
            contact_id=row.contact_id,
            source_type="refund",
            source_id=row.id,
            desired=desired,
        )
        return

    remove_assignment(db, source_type="refund", source_id=row.id)


def notification_intent(db, config, row, *, event: str):
    settings = notifications_of(get_workspace_settings(db, config))
    enabled = settings.get(event, False)
    intent = NotificationOut(
        status="pending" if enabled else "disabled", template=notification_template_name(event),
        detail="Waiting for Kipps." if enabled else "Disabled in workspace notification settings.",
    )
    row.notification = intent.model_dump()
    logger.info("Refund notification intent recorded", extra={"refund_id": row.id, "delivery": intent.status, "event": event})


def _refund_values(db, row, event: str) -> tuple[str, ...]:
    contact = db.get(Contact, row.contact_id) if row.contact_id else None
    name = contact.name if contact and row.identity_verified else "there"
    common = (name, row.id, row.course_title)
    if event == "refundApproved":
        return (*common, f"₹{row.amount:,}")
    if event in ("refundRejected", "refundNeedsInfo"):
        return (*common, row.decision_note)
    return common


def send_refund_notification_task(db, config, refund_id: str, event: str) -> None:
    """Background-task entry point for a committed refund notification."""
    from kflow_db import RefundRequest
    from kflow_api.services.learner_messages import send_learner_update

    row = db.get(RefundRequest, refund_id)
    if row is None or row.notification.get("status") != "pending":
        return
    result = send_learner_update(
        db, config, event=event,
        phone=row.phone if row.identity_verified else row.conversation_phone,
        values=_refund_values(db, row, event),
    )
    row.notification = NotificationOut(
        status=result, template=notification_template_name(event),
        detail="Accepted by Kipps." if result == "sent" else "Message was not sent.",
    ).model_dump()
    db.commit()


def after_refund_commit(db, config, row, *, notification_event: str | None = None):
    from kflow_api.services.background import dispatch

    # Activity integration point: emit the committed RefundCommand once by
    # its id. Actor, action, note and timestamp are durable in that record.
    # Never attach an unverified claimant's tags to a different phone's inbox.
    if row.contact_id and row.identity_verified and row.kipps_contact_id:
        from kflow_api.services.tag_sync import sync_contact_tags_task
        dispatch(sync_contact_tags_task, db, config, row.contact_id)
    if notification_event and row.notification.get("status") == "pending":
        dispatch(send_refund_notification_task, db, config, row.id, notification_event)
