"""Pure KFlow domain rules.

No FastAPI, SQLAlchemy, or provider SDK imports here. Services call these
functions so the same policy is enforced by admin routes, agent tools, and
future jobs.
"""

from .enrollment import (
    ACTIVE_ENROLLMENT_STATUSES,
    ENROLLABLE_BATCH_STATUSES,
    RuleResult,
    check_batch_enrollable,
    check_course_enrollable,
    evaluate_enrollment,
    seats_left,
)
from .orders import (
    ALLOWED_TRANSITIONS,
    ORDER_STATUSES,
    TransitionResult,
    apply_transition,
    can_transition,
    is_terminal,
)

__all__ = [
    "ACTIVE_ENROLLMENT_STATUSES",
    "ALLOWED_TRANSITIONS",
    "ENROLLABLE_BATCH_STATUSES",
    "ORDER_STATUSES",
    "RuleResult",
    "TransitionResult",
    "apply_transition",
    "can_transition",
    "check_batch_enrollable",
    "check_course_enrollable",
    "evaluate_enrollment",
    "is_terminal",
    "seats_left",
]
