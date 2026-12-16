"""Enrollment eligibility rules.

A learner can enroll only when the course is Live, the batch is open, and
the batch has a seat left. A batch capacity of 0/negative means "no configured
cap" (matches `ToolBatchOut.seatsLeft: null` in the course lookup tools).
Dropped enrollments do not occupy seats.
"""

from __future__ import annotations

from dataclasses import dataclass

ACTIVE_ENROLLMENT_STATUSES = frozenset({"active", "stalled", "completed"})
ENROLLABLE_BATCH_STATUSES = frozenset({"enrolling"})


@dataclass(frozen=True)
class RuleResult:
    allowed: bool
    code: str | None = None
    message: str | None = None


def seats_left(capacity: int, enrolled_count: int) -> int | None:
    """Remaining seats, or None when the batch has no configured cap."""
    if capacity <= 0:
        return None
    return max(capacity - enrolled_count, 0)


def check_course_enrollable(course_status: str) -> RuleResult:
    if course_status != "Live":
        return RuleResult(
            allowed=False,
            code="COURSE_NOT_LIVE",
            message="This course is not live yet, so enrollment is closed",
        )
    return RuleResult(allowed=True)


def check_batch_enrollable(
    batch_status: str,
    capacity: int,
    enrolled_count: int,
    *,
    enforce_capacity: bool = True,
) -> RuleResult:
    if batch_status not in ENROLLABLE_BATCH_STATUSES:
        return RuleResult(
            allowed=False,
            code="BATCH_CLOSED",
            message=f"This batch is not open for enrollment (status: {batch_status})",
        )
    if not enforce_capacity:
        return RuleResult(allowed=True)
    remaining = seats_left(capacity, enrolled_count)
    if remaining is not None and remaining <= 0:
        return RuleResult(
            allowed=False,
            code="BATCH_FULL",
            message="This batch is full",
        )
    return RuleResult(allowed=True)


def evaluate_enrollment(
    *,
    course_status: str,
    already_enrolled: bool = False,
    batch_status: str | None = None,
    batch_capacity: int = 0,
    enrolled_count: int = 0,
    require_batch: bool = False,
    require_live_course: bool = True,
    enforce_capacity: bool = True,
) -> RuleResult:
    """Full eligibility check for creating an enrollment."""
    if already_enrolled:
        return RuleResult(
            allowed=False,
            code="ALREADY_ENROLLED",
            message="This learner is already enrolled in this course",
        )
    if require_live_course:
        course_result = check_course_enrollable(course_status)
        if not course_result.allowed:
            return course_result
    if batch_status is None:
        if require_batch:
            return RuleResult(
                allowed=False,
                code="BATCH_REQUIRED",
                message="A batch is required to enroll in this course",
            )
        return RuleResult(allowed=True)
    return check_batch_enrollable(
        batch_status,
        batch_capacity,
        enrolled_count,
        enforce_capacity=enforce_capacity,
    )
