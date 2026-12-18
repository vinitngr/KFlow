"""Derived tags and explicit deferred notification intent (no invented send API)."""
import logging

from kflow_core import tag_slug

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
