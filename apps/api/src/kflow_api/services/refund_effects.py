"""Derived tags and explicit deferred notification intent (no invented send API)."""
import logging

from sqlalchemy import delete
from kflow_db import ContactTag
from kflow_api.schemas.refunds import NotificationOut
from kflow_api.services.settings import get_workspace_settings, notifications_of
from kflow_api.services.tags import ensure_tag, assign_tag

logger = logging.getLogger("kflow.refunds")


def update_refund_tags(db, row):
    db.execute(delete(ContactTag).where(ContactTag.source_type == "refund", ContactTag.source_id == row.id))
    if not row.contact_id or not row.identity_verified:
        return
    for slug in ("refund-requested", f"refund-{row.status.lower().replace('_', '-')}", f"refund-reason-{row.reason_code.replace('_', '-')}"):
        tag = ensure_tag(db, slug=slug, name=slug.replace("-", " ").title(), type="refund")
        assign_tag(db, contact_id=row.contact_id, tag_id=tag.id, source_type="refund", source_id=row.id)


def notification_intent(db, config, row, *, received=False):
    settings = notifications_of(get_workspace_settings(db, config))
    enabled = settings.get("refundReceived" if received else "refundStatusUpdated", True)
    template = "refund_received" if received else {
        "IN_PROCESS": "refund_approved", "DECLINED": "refund_rejected",
        "MANUAL_REVIEW": "refund_need_info",
    }.get(row.status)
    intent = NotificationOut(
        status="deferred" if enabled else "disabled", template=template,
        detail="Not sent: Kipps template delivery is not integrated." if enabled else "Disabled in workspace notification settings.",
    )
    row.notification = intent.model_dump()
    # Future sender: honor quiet hours and current settings, use a durable
    # outbox keyed by refund id + version, and only mark delivered on success.
    # Template names above are local artifacts, not verified Kipps templates.
    logger.info("Refund notification intent recorded", extra={"refund_id": row.id, "delivery": intent.status, "template": template})


def after_refund_commit(db, config, row):
    # Activity integration point: emit the committed RefundCommand once by
    # its id. Actor, action, note and timestamp are durable in that record.
    # Never attach an unverified claimant's tags to a different phone's inbox.
    if row.contact_id and row.identity_verified and row.kipps_contact_id:
        from kflow_api.services.tag_sync import push_contact_tags
        push_contact_tags(db, config, row.contact_id)
