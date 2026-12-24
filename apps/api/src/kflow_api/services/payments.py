"""Payment gateway access, order lifecycle events, and policy sweeps.

All Razorpay specifics stay inside `kflow_payments`; this module only talks to
the provider-neutral `PaymentGateway` protocol, maps its errors to API errors,
and applies generic outcomes to orders/enrollments. Nothing here knows a
provider field name.
"""

from __future__ import annotations

import re
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kflow_core import (
    apply_transition,
    is_overdue,
    link_expiry,
    order_expires_at,
    payment_amount_accepted,
    to_subunits,
)
from kflow_db import Order, PaymentEvent, WorkspaceSettings, utcnow
from kflow_payments import (
    PaymentFailed,
    PaymentGateway,
    PaymentIgnored,
    PaymentLinkRequest,
    PaymentSucceeded,
    WebhookEvent,
    create_gateway,
)

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.settings_policies import PaymentGatewaySettings
from kflow_api.services.settings import payment_gateway_configured, payment_gateway_of

# Order ids are short and readable: ORD-<8 hex>. Payment link reference ids add
# the link generation, `ORD-<hex>-L3`, so a webhook for an older link still
# resolves to the same order (Razorpay requires a unique reference per link).
_ORDER_REF_RE = re.compile(r"^ORD-[0-9a-f]{8}(?:-L(\d+))?$")

ACTIVE_ORDER_STATUSES = ("pending", "failed")


def order_id_from_reference(reference_id: str | None) -> str | None:
    """`ORD-abc12345-L3` → `ORD-abc12345`; None when the reference is not ours."""
    reference = (reference_id or "").strip().lstrip("#")
    match = _ORDER_REF_RE.match(reference)
    if match is None:
        return None
    return reference.split("-L", 1)[0]


def new_order_id(db: Session) -> str:
    for _ in range(5):
        candidate = f"ORD-{uuid4().hex[:8]}"
        if db.get(Order, candidate) is None:
            return candidate
    return f"ORD-{uuid4().hex}"


def payment_error(exc: Exception) -> ApiError:
    """Map provider-neutral gateway errors onto the API error envelope."""
    from kflow_payments import (
        PaymentConfigError,
        PaymentTransportError,
        PaymentTransportTimeout,
        PaymentUpstreamError,
    )

    if isinstance(exc, PaymentConfigError):
        return ApiError(503, "CONFIG_ERROR", str(exc))
    if isinstance(exc, PaymentTransportTimeout):
        return ApiError(504, "UPSTREAM_TIMEOUT", "The payment gateway did not respond in time")
    if isinstance(exc, PaymentUpstreamError):
        return ApiError(502, "UPSTREAM_ERROR", str(exc))
    if isinstance(exc, PaymentTransportError):
        return ApiError(502, "UPSTREAM_ERROR", "Could not reach the payment gateway")
    return ApiError(502, "UPSTREAM_ERROR", "The payment gateway rejected the request")


def call_gateway(func):
    """Run a gateway call, mapping provider-neutral errors to the API envelope."""
    try:
        return func()
    except ApiError:
        raise
    except Exception as exc:
        raise payment_error(exc) from exc


def gateway_for_workspace(db: Session, *, provider, key_id, key_secret, webhook_secret, transport) -> PaymentGateway:
    """Build the configured gateway from the workspace settings row.

    Raises 503 CONFIG_ERROR when the workspace has no complete configuration;
    `transport` lets tests inject a fake HTTP layer without monkeypatching.
    """
    if provider == "none":
        raise ApiError(
            503,
            "CONFIG_ERROR",
            "No payment gateway is configured. Add test keys in Settings → Payments.",
        )
    try:
        return create_gateway(
            provider,
            razorpay_key_id=key_id,
            razorpay_key_secret=key_secret,
            razorpay_webhook_secret=webhook_secret,
            transport=transport,
        )
    except Exception as exc:  # invalid/disabled credentials
        raise payment_error(exc) from exc


def create_link_for_order(
    db: Session,
    gateway: PaymentGateway,
    order: Order,
    course,
    contact,
    policy: dict[str, object],
    *,
    link_number: int = 1,
) -> None:
    """Create a payment link and store it on the (uncommitted) order row.

    `link_number` counts from 1; the reference id embeds it so webhooks for any
    generation of the link resolve back to the same order.
    """
    now = utcnow()
    # Every new link gets a fresh expiry window from `now`; regenerating an
    # order must not reuse the previous link's `link_expires_at` (which may
    # already be in the past and would be rejected by the gateway).
    expires_at = link_expiry(now, int(policy["paymentLinkExpiryMinutes"]))
    link = call_gateway(
        lambda: gateway.create_payment_link(
            PaymentLinkRequest(
                order_id=order.id,
                reference_id=f"{order.id}-L{link_number}",
                amount_subunits=to_subunits(order.amount, order.currency),
                currency=order.currency,
                description=f"Enrollment: {course.title}",
                customer_name=contact.name,
                customer_phone=contact.phone,
                customer_email=contact.email,
                expires_at=expires_at,
                accept_partial=bool(policy["allowPartialPayments"]),
            )
        )
    )
    order.provider = gateway.name
    order.provider_link_id = link.provider_link_id
    order.payment_url = link.url
    order.link_expires_at = link.expires_at or expires_at


def regenerate_link(
    db: Session,
    gateway: PaymentGateway,
    order: Order,
    policy: dict[str, object],
    config=None,
) -> Order:
    """Create a replacement link for a pending/failed unpaid order.

    A failed order returns to pending first (the state machine allows it), the
    regeneration counter increments, and the new reference supersedes the old
    link — which stays payable in the provider until it expires.
    """
    from kflow_core import can_regenerate_link

    decision = can_regenerate_link(
        allowed=bool(policy["allowLinkRegeneration"]),
        regeneration_count=order.link_regeneration_count,
        max_regenerations=int(policy["maxLinkRegenerations"]),
    )
    if not decision.allowed:
        raise ApiError(409, "CONFLICT", decision.message or "Payment link regeneration is not allowed")
    if order.status == "failed":
        result = apply_transition(order.status, "pending")
        if not result.allowed:
            raise ApiError(409, "CONFLICT", result.message or "This order cannot be paid")
        order.status = "pending"
        from kflow_api.services import tags

        tags.on_order_changed(db, order)
    if order.status != "pending":
        raise ApiError(409, "CONFLICT", "Only unpaid orders can get a new payment link")
    old_link_expired = order.link_expires_at is not None and order.link_expires_at <= utcnow()

    course = order.course
    contact = order.contact
    create_link_for_order(
        db,
        gateway,
        order,
        course,
        contact,
        policy,
        link_number=order.link_regeneration_count + 2,
    )
    order.link_regeneration_count += 1
    db.commit()
    db.refresh(order)
    if old_link_expired and config is not None:
        from kflow_api.services.background import dispatch
        from kflow_api.services.learner_messages import send_order_update_task

        dispatch(send_order_update_task, db, config, order.id, "paymentLinkExpired")
    return order


def sweep_orders(db: Session, ws: WorkspaceSettings, config=None) -> int:
    """Enforce the unpaid-order timing policies (lazy, also callable as a job).

    - `expireUnpaidOrdersAfterDays`: a pending order older than N days is
      cancelled and its seat released (hard backstop).
    - `autoDropUnpaidAfterGrace`: when on, the seat is dropped as soon as the
      grace period past link expiry ends; when off, the seat is held until the
      expiry deadline above.
    """
    from kflow_api.services.settings import payment_policy_of

    policy = payment_policy_of(ws)
    grace_days = int(policy["paymentGraceDays"])
    expiry_minutes = int(policy["paymentLinkExpiryMinutes"])
    expire_after_days = int(policy["expireUnpaidOrdersAfterDays"])
    auto_drop = bool(policy["autoDropUnpaidAfterGrace"])
    now = utcnow()

    changed = 0
    touched_contacts: set[str] = set()
    for order in db.scalars(select(Order).where(Order.status == "pending")):
        overdue = is_overdue(
            now,
            link_expires_at=order.link_expires_at,
            created_at=order.created_at,
            expiry_minutes=expiry_minutes,
            grace_days=grace_days,
        )
        expired = now > order_expires_at(order.created_at, expire_after_days)
        if expired or (auto_drop and overdue):
            if cancel_unpaid_order(db, order, event_type="order.swept"):
                touched_contacts.add(order.contact_id)
                changed += 1
    if changed:
        db.commit()
        if config is not None:
            from kflow_api.services.background import dispatch
            from kflow_api.services.tag_sync import sync_contact_tags_task

            for contact_id in touched_contacts:
                dispatch(sync_contact_tags_task, db, config, contact_id)
    return changed


def cancel_unpaid_order(db: Session, order: Order, *, actor=None,
                         event_type: str = "order.cancelled") -> bool:
    """Close an unpaid order and release the seat it held, if any."""
    if order.status == "paid":
        return False
    result = apply_transition(order.status, "cancelled")
    if not result.allowed or not result.changed:
        return False
    order.status = "cancelled"
    from kflow_api.services.activity_commerce import order_activity

    order_activity(db, order, event_type, actor)
    from kflow_api.services import tags

    tags.on_order_changed(db, order)
    enrollment = order.enrollment
    if enrollment is not None and enrollment.status != "dropped":
        enrollment.status = "dropped"
        tags.on_enrollment_changed(db, enrollment)
    return True


def apply_payment_webhook(
    db: Session,
    gateway: PaymentGateway,
    config,
    raw_body: bytes,
    headers: dict[str, str],
) -> dict[str, object]:
    """Verify, dedupe, and apply one inbound payment webhook.

    Signature verification and payload parsing happen inside the adapter, which
    owns every provider-specific detail. This function only deals in the
    normalized `WebhookEvent` outcome, so adding another gateway later changes
    nothing here.
    """
    from kflow_api.services.settings import get_workspace_settings

    try:
        event: WebhookEvent = gateway.verify_webhook(raw_body, headers)
    except Exception as exc:
        raise _webhook_error(exc) from exc

    ws = get_workspace_settings(db, config)
    existing = db.scalar(
        select(PaymentEvent).where(
            PaymentEvent.provider == event.provider,
            PaymentEvent.event_id == event.event_id,
        )
    )
    if existing is not None:
        return {"ok": True, "duplicate": True, "applied": False}

    order = _order_for_event(db, event)
    applied = _apply_outcome(db, ws, event, order) if order is not None else False
    db.add(
        PaymentEvent(
            provider=event.provider,
            event_id=event.event_id,
            event_type=event.event_type,
            order_id=order.id if order is not None else None,
            payload=dict(event.payload),
        )
    )
    try:
        db.commit()
    except IntegrityError:
        # A concurrent retry stored the event first; the unique constraint is
        # the race-safe dedupe, so report this attempt as a duplicate.
        db.rollback()
        return {"ok": True, "duplicate": True, "applied": False}
    if order is not None:
        db.refresh(order)
    if applied and order is not None:
        from kflow_api.services.background import dispatch
        from kflow_api.services.tag_sync import sync_contact_tags_task

        dispatch(sync_contact_tags_task, db, config, order.contact_id)
        if order.status in ("paid", "failed"):
            from kflow_api.services.learner_messages import send_order_update_task

            dispatch(
                send_order_update_task, db, config, order.id,
                "paymentReceived" if order.status == "paid" else "paymentFailed",
            )
    return {
        "ok": True,
        "duplicate": False,
        "applied": applied,
        "orderStatus": order.status if order is not None else None,
    }


def _webhook_error(exc: Exception) -> ApiError:
    from kflow_payments import (
        WebhookPayloadError,
        WebhookReplayError,
        WebhookVerificationError,
    )

    if isinstance(exc, WebhookVerificationError):
        return ApiError(401, "INVALID_SIGNATURE", "The webhook signature is missing or invalid")
    if isinstance(exc, WebhookReplayError):
        return ApiError(400, "REPLAY_REJECTED", "The webhook event is outside the accepted replay window")
    if isinstance(exc, WebhookPayloadError):
        return ApiError(400, "VALIDATION_ERROR", "The webhook body is not a valid payment event")
    return payment_error(exc)


def _order_for_event(db: Session, event: WebhookEvent) -> Order | None:
    """Resolve the order from the link reference, falling back to the link id.

    Older links (created before regeneration numbering) resolve by reference
    prefix, so every generation of a link maps to the same order.
    """
    outcome = event.outcome
    order_id = order_id_from_reference(getattr(outcome, "reference_id", None))
    if order_id is not None:
        order = db.get(Order, order_id)
        if order is not None:
            return order
    link_id = getattr(outcome, "provider_link_id", None)
    if link_id:
        return db.scalar(select(Order).where(Order.provider_link_id == link_id))
    return None


def _apply_outcome(db: Session, ws: WorkspaceSettings, event: WebhookEvent, order: Order) -> bool:
    """Apply one normalized outcome to the order. Returns whether state changed.

    The enrollment is ensured for paid events; seats are released only by the
    policy sweep (auto-drop / expiry), never by a failed payment attempt.
    """
    from kflow_api.services.enrollments import ensure_paid_enrollment
    from kflow_api.services.settings import payment_policy_of

    if isinstance(event.outcome, PaymentIgnored):
        # Expired/unknown events keep the order pending; the sweep decides when
        # the grace period is over.
        return False

    if isinstance(event.outcome, PaymentFailed):
        result = apply_transition(order.status, "failed")
        if not result.allowed or not result.changed:
            return False
        order.status = "failed"
        from kflow_api.services import tags

        tags.on_order_changed(db, order)
        return True

    # PaymentSucceeded
    if not isinstance(event.outcome, PaymentSucceeded):
        return False
    policy = payment_policy_of(ws)
    expected = to_subunits(order.amount, order.currency)
    paid = event.outcome.amount_subunits
    decision = payment_amount_accepted(
        paid, expected, allow_partial=bool(policy["allowPartialPayments"])
    )
    if not decision.allowed:
        return False
    if paid is not None and paid < expected:
        # Partial payments record what arrived and keep the order pending
        # until the full amount lands (Razorpay sends `partially_paid`).
        order.paid_amount_minor = paid
        return True
    result = apply_transition(order.status, "paid")
    if not result.allowed or not result.changed:
        return False
    order.status = "paid"
    order.paid_amount_minor = paid
    order.provider_payment_id = event.outcome.provider_payment_id
    order.paid_at = event.occurred_at.replace(tzinfo=None)
    from kflow_api.services import tags

    tags.on_order_changed(db, order)
    ensure_paid_enrollment(db, order)
    from kflow_api.services.activity_commerce import order_activity

    order_activity(db, order, "payment.paid")
    return True
