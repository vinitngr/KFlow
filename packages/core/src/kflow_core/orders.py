"""Order payment state machine.

Only verified provider events move an order to `paid`; chat never does.
Repeating the same target status is idempotent (safe for webhook retries).
"""

from __future__ import annotations

from dataclasses import dataclass

ORDER_STATUSES = frozenset({"pending", "paid", "failed", "cancelled"})
# Orders that still expect payment (and therefore mark the learner unpaid).
UNPAID_ORDER_STATUSES = frozenset({"pending", "failed"})

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({"paid", "failed", "cancelled"}),
    # A failed attempt can still succeed later (retry on the same order).
    "failed": frozenset({"pending", "paid", "cancelled"}),
    "paid": frozenset(),
    "cancelled": frozenset(),
}


@dataclass(frozen=True)
class TransitionResult:
    status: str
    changed: bool
    allowed: bool
    code: str | None = None
    message: str | None = None


def can_transition(current: str, target: str) -> bool:
    if current not in ORDER_STATUSES or target not in ORDER_STATUSES:
        return False
    if current == target:
        return True
    return target in ALLOWED_TRANSITIONS[current]


def is_terminal(status: str) -> bool:
    return status in ORDER_STATUSES and not ALLOWED_TRANSITIONS[status]


def apply_transition(current: str, target: str) -> TransitionResult:
    """Evaluate `current -> target` without mutating anything."""
    if current not in ORDER_STATUSES:
        return TransitionResult(
            status=current,
            changed=False,
            allowed=False,
            code="UNKNOWN_ORDER_STATUS",
            message=f"Unknown order status: {current}",
        )
    if target not in ORDER_STATUSES:
        return TransitionResult(
            status=current,
            changed=False,
            allowed=False,
            code="UNKNOWN_ORDER_STATUS",
            message=f"Unknown order status: {target}",
        )
    if current == target:
        return TransitionResult(status=current, changed=False, allowed=True)
    if target not in ALLOWED_TRANSITIONS[current]:
        return TransitionResult(
            status=current,
            changed=False,
            allowed=False,
            code="INVALID_TRANSITION",
            message=f"Cannot move an order from {current} to {target}",
        )
    return TransitionResult(status=target, changed=True, allowed=True)
