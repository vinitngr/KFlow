"""Pure payment/order timing and policy helpers.

Dates enter as aware/naive consistently from callers; these helpers do simple
arithmetic so services, tests, and future jobs agree on overdue semantics.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .enrollment import RuleResult

INR_SUBUNITS = 100


def to_subunits(amount_major: int, currency: str = "INR") -> int:
    # Supported policy currency is INR (two decimal subunits).
    return amount_major * INR_SUBUNITS


def link_expiry(now: datetime, expiry_minutes: int) -> datetime:
    return now + timedelta(minutes=expiry_minutes)


def link_expired(now: datetime, expires_at: datetime | None, created_at: datetime, expiry_minutes: int) -> bool:
    deadline = expires_at or link_expiry(created_at, expiry_minutes)
    return now > deadline


def grace_ends_at(
    *,
    link_expires_at: datetime | None,
    created_at: datetime,
    expiry_minutes: int,
    grace_days: int,
) -> datetime:
    base = link_expires_at or link_expiry(created_at, expiry_minutes)
    return base + timedelta(days=grace_days)


def is_overdue(
    now: datetime,
    *,
    link_expires_at: datetime | None,
    created_at: datetime,
    expiry_minutes: int,
    grace_days: int,
) -> bool:
    return now > grace_ends_at(
        link_expires_at=link_expires_at,
        created_at=created_at,
        expiry_minutes=expiry_minutes,
        grace_days=grace_days,
    )


def order_expires_at(created_at: datetime, expire_after_days: int) -> datetime:
    return created_at + timedelta(days=expire_after_days)


def can_regenerate_link(
    *, allowed: bool, regeneration_count: int, max_regenerations: int
) -> RuleResult:
    if not allowed:
        return RuleResult(
            allowed=False,
            code="LINK_REGENERATION_DISABLED",
            message="Payment link regeneration is disabled in workspace settings",
        )
    if max_regenerations > 0 and regeneration_count >= max_regenerations:
        return RuleResult(
            allowed=False,
            code="LINK_REGENERATION_LIMIT",
            message=(
                "This order has reached the payment link regeneration limit "
                f"({max_regenerations})"
            ),
        )
    return RuleResult(allowed=True)


def payment_amount_accepted(
    paid_subunits: int | None,
    expected_subunits: int,
    *,
    allow_partial: bool,
) -> RuleResult:
    if paid_subunits is None or paid_subunits <= 0:
        return RuleResult(
            allowed=False,
            code="INVALID_PAYMENT_AMOUNT",
            message="The payment amount is missing or not positive",
        )
    if paid_subunits < expected_subunits and not allow_partial:
        return RuleResult(
            allowed=False,
            code="PARTIAL_PAYMENT_NOT_ALLOWED",
            message="Partial payments are disabled in workspace settings",
        )
    return RuleResult(allowed=True)
