"""Send configured learner updates after their business transaction commits."""

import logging

from kflow_db import Contact, Course, Order, utcnow
from kflow_kipps_client import KippsClient, KippsConfig, KippsError

from kflow_api.services.settings import get_workspace_settings, notifications_of

logger = logging.getLogger("kflow.learner_messages")


def send_learner_update(db, config, *, event: str, phone: str, values: tuple[str, ...]) -> str:
    """Return sent, disabled, unconfigured, or failed without rolling back the event.

    The caller must invoke this only for a newly committed state change. Kipps
    has no verified idempotency field, so callers own retry deduplication.
    """
    enabled = notifications_of(get_workspace_settings(db, config)).get(event, False)
    if not enabled:
        return "disabled"
    if not all((config.kipps_api_token.strip(), config.kipps_agent_uuid.strip(),
                config.kipps_whatsapp_number.strip(), phone.strip())):
        logger.warning("Learner update skipped: Kipps sender is not configured", extra={"event": event})
        return "unconfigured"
    client = KippsClient(KippsConfig(
        base_url=config.kipps_api_base_url,
        api_key=config.kipps_api_token,
        timeout_seconds=config.kipps_api_timeout_seconds,
        max_retries=0,
    ))
    try:
        client.messages.send_notification(
            agent_uuid=config.kipps_agent_uuid,
            whatsapp_number=config.kipps_whatsapp_number,
            to=phone, event=event, values=values,
        )
    except (KippsError, ValueError, KeyError) as exc:
        logger.warning("Learner update failed", extra={"event": event, "error_type": type(exc).__name__})
        return "failed"
    logger.info("Learner update accepted by Kipps", extra={"event": event})
    return "sent"


def send_order_update_task(db, config, order_id: str, event: str) -> None:
    """Background-task entry point for a committed order notification."""
    order = db.get(Order, order_id)
    if order is not None:
        send_order_update(db, config, order, event=event)


def send_order_update(db, config, order, *, event: str) -> str:
    """Read the committed order and supply the exact body variables available."""
    contact = db.get(Contact, order.contact_id)
    course = db.get(Course, order.course_id)
    if contact is None or course is None:
        return "missing_details"
    amount = f"₹{order.amount:,}" if order.currency == "INR" else f"{order.currency} {order.amount:,}"
    common = (contact.name, amount, course.title, order.id)
    if event == "paymentReceived":
        values = common
    elif event in ("paymentFailed", "paymentReminder", "paymentLinkExpired"):
        if not order.payment_url or (order.link_expires_at and order.link_expires_at <= utcnow()):
            return "missing_details"
        values = (contact.name, course.title, order.id, order.payment_url, amount) if event == "paymentLinkExpired" else (*common, order.payment_url)
    else:
        raise ValueError(f"Unsupported order update: {event}")
    return send_learner_update(db, config, event=event, phone=contact.phone, values=values)
