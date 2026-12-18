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
    UNPAID_ORDER_STATUSES,
    TransitionResult,
    apply_transition,
    can_transition,
    is_terminal,
)
from .demand import (
    DEMAND_INTEREST_LEVELS,
    DEMAND_STATUSES,
    MATCH_THRESHOLD,
    candidate_score,
    merge_entry_fields,
    merge_interest_level,
    normalize_topic,
    should_merge_topic,
    topic_match_score,
    topic_tokens,
)
from .phone import normalize_phone
from .progress import (
    STALLED_AFTER_DAYS,
    attendance_progress_percent,
    learner_status,
)
from .tags import (
    ENROLLED_TAG_NAME,
    ENROLLED_TAG_SLUG,
    demand_tag_name,
    demand_tag_slug,
    enrollment_batch_tag_name,
    enrollment_batch_tag_slug,
    enrollment_tag_name,
    enrollment_tag_slug,
    tag_slug,
    unpaid_tag_name,
    unpaid_tag_slug,
)

__all__ = [
    "ACTIVE_ENROLLMENT_STATUSES",
    "DEMAND_INTEREST_LEVELS",
    "DEMAND_STATUSES",
    "STALLED_AFTER_DAYS",
    "ENROLLED_TAG_NAME",
    "ENROLLED_TAG_SLUG",
    "MATCH_THRESHOLD",
    "ALLOWED_TRANSITIONS",
    "ENROLLABLE_BATCH_STATUSES",
    "ORDER_STATUSES",
    "RuleResult",
    "UNPAID_ORDER_STATUSES",
    "TransitionResult",
    "apply_transition",
    "attendance_progress_percent",
    "can_regenerate_link",
    "can_transition",
    "candidate_score",
    "check_batch_enrollable",
    "check_course_enrollable",
    "evaluate_enrollment",
    "demand_tag_name",
    "demand_tag_slug",
    "enrollment_batch_tag_name",
    "enrollment_batch_tag_slug",
    "enrollment_tag_name",
    "enrollment_tag_slug",
    "grace_ends_at",
    "is_overdue",
    "is_terminal",
    "learner_status",
    "normalize_phone",
    "normalize_topic",
    "link_expired",
    "link_expiry",
    "order_expires_at",
    "payment_amount_accepted",
    "seats_left",
    "should_merge_topic",
    "tag_slug",
    "topic_match_score",
    "topic_tokens",
    "to_subunits",
    "unpaid_tag_name",
    "unpaid_tag_slug",
    "merge_entry_fields",
    "merge_interest_level",
]
