from __future__ import annotations

from kflow_core import apply_transition, can_transition, is_terminal


def test_pending_can_be_paid_failed_or_cancelled() -> None:
    for target in ("paid", "failed", "cancelled"):
        result = apply_transition("pending", target)
        assert result.allowed and result.changed
        assert result.status == target


def test_repeated_transition_is_idempotent() -> None:
    paid = apply_transition("paid", "paid")
    assert paid.allowed and not paid.changed
    assert paid.status == "paid"

    pending = apply_transition("pending", "pending")
    assert pending.allowed and not pending.changed


def test_invalid_transitions_are_refused() -> None:
    paid_to_pending = apply_transition("paid", "pending")
    assert not paid_to_pending.allowed
    assert paid_to_pending.code == "INVALID_TRANSITION"
    assert paid_to_pending.status == "paid"

    cancelled_to_paid = apply_transition("cancelled", "paid")
    assert not cancelled_to_paid.allowed

    failed_to_paid = apply_transition("failed", "paid")
    assert failed_to_paid.allowed and failed_to_paid.changed

    unknown = apply_transition("pending", "refunded")
    assert not unknown.allowed and unknown.code == "UNKNOWN_ORDER_STATUS"


def test_terminal_and_can_transition_helpers() -> None:
    assert is_terminal("paid")
    assert is_terminal("cancelled")
    assert not is_terminal("pending")
    assert can_transition("pending", "paid")
    assert can_transition("paid", "paid")
    assert not can_transition("paid", "cancelled")
