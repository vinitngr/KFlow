from __future__ import annotations

import pytest
from kflow_core import (
    check_batch_enrollable,
    check_course_enrollable,
    evaluate_enrollment,
    seats_left,
)


def test_seats_left() -> None:
    assert seats_left(30, 0) == 30
    assert seats_left(30, 30) == 0
    assert seats_left(30, 35) == 0
    assert seats_left(0, 12) is None
    assert seats_left(-1, 12) is None


def test_course_must_be_live() -> None:
    assert check_course_enrollable("Live").allowed
    draft = check_course_enrollable("Draft")
    assert not draft.allowed
    assert draft.code == "COURSE_NOT_LIVE"


def test_batch_must_be_open_and_have_a_seat() -> None:
    assert check_batch_enrollable("enrolling", 2, 1).allowed
    assert check_batch_enrollable("enrolling", 0, 100).allowed

    closed = check_batch_enrollable("active", 10, 0)
    assert not closed.allowed and closed.code == "BATCH_CLOSED"

    full = check_batch_enrollable("enrolling", 2, 2)
    assert not full.allowed and full.code == "BATCH_FULL"

    over = check_batch_enrollable("enrolling", 2, 3)
    assert not over.allowed and over.code == "BATCH_FULL"


def test_evaluate_enrollment_rules() -> None:
    assert evaluate_enrollment(course_status="Live", batch_status="enrolling", batch_capacity=1, enrolled_count=0).allowed

    duplicate = evaluate_enrollment(
        course_status="Live", already_enrolled=True, batch_status="enrolling", batch_capacity=5
    )
    assert not duplicate.allowed and duplicate.code == "ALREADY_ENROLLED"

    draft = evaluate_enrollment(course_status="Draft", require_batch=True)
    assert not draft.allowed and draft.code == "COURSE_NOT_LIVE"

    missing_batch = evaluate_enrollment(course_status="Live", require_batch=True)
    assert not missing_batch.allowed and missing_batch.code == "BATCH_REQUIRED"

    # Admin manual enrollment may leave a learner unassigned.
    assert evaluate_enrollment(course_status="Live", require_batch=False).allowed

    full = evaluate_enrollment(
        course_status="Live",
        batch_status="enrolling",
        batch_capacity=2,
        enrolled_count=2,
    )
    assert not full.allowed and full.code == "BATCH_FULL"
