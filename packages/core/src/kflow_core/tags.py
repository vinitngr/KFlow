"""Pure tag naming and slug rules."""

from __future__ import annotations

import re

_NON_SLUG = re.compile(r"[^a-z0-9]+")


def tag_slug(value: str) -> str:
    """Lowercase kebab-case slug; stable identifier and Kipps tag name."""
    return _NON_SLUG.sub("-", value.strip().lower()).strip("-")


# The one tag every actively enrolled contact carries, regardless of course.
ENROLLED_TAG_SLUG = "enrolled"
ENROLLED_TAG_NAME = "Enrolled"


def enrollment_tag_slug(course_id: str) -> str:
    return tag_slug(f"enrolled-{course_id}")


def enrollment_tag_name(course_title: str) -> str:
    return f"Enrolled: {course_title.strip()}"


def enrollment_batch_tag_slug(batch_id: str) -> str:
    return tag_slug(f"batch-{batch_id}")


def enrollment_batch_tag_name(course_title: str, batch_name: str) -> str:
    """Display name only; the slug stays keyed to the batch id so renames and
    moves never need a new tag."""
    return f"Batch: {course_title.strip()} — {batch_name.strip()}"


def unpaid_tag_slug(course_id: str) -> str:
    return tag_slug(f"unpaid-{course_id}")


def unpaid_tag_name(course_title: str) -> str:
    return f"Unpaid: {course_title.strip()}"


def demand_tag_slug(demand_id: str) -> str:
    return tag_slug(f"demand-{demand_id}")


def demand_tag_name(topic: str) -> str:
    return f"Demand: {topic.strip()}"
