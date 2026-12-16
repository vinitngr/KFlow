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
from .payments import (
    can_regenerate_link,
    grace_ends_at,
    is_overdue,
    link_expired,
    link_expiry,
    order_expires_at,
    payment_amount_accepted,
    to_subunits,
)
from .orders import (
    ALLOWED_TRANSITIONS,
    ORDER_STATUSES,
    TransitionResult,
    apply_transition,
    can_transition,
    is_terminal,
)
from .tags import enrollment_tag_name, enrollment_tag_slug, tag_slug

__all__ = [
    "ACTIVE_ENROLLMENT_STATUSES",
    "ALLOWED_TRANSITIONS",
    "ENROLLABLE_BATCH_STATUSES",
    "ORDER_STATUSES",
    "RuleResult",
    "TransitionResult",
    "apply_transition",
    "can_regenerate_link",
    "can_transition",
    "check_batch_enrollable",
    "check_course_enrollable",
    "evaluate_enrollment",
    "enrollment_tag_name",
    "enrollment_tag_slug",
    "grace_ends_at",
    "is_overdue",
    "is_terminal",
    "link_expired",
    "link_expiry",
    "order_expires_at",
    "payment_amount_accepted",
    "seats_left",
    "tag_slug",
    "to_subunits",
]
