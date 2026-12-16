"""Pure tag naming and slug rules."""

from __future__ import annotations

import re

_NON_SLUG = re.compile(r"[^a-z0-9]+")


def tag_slug(value: str) -> str:
    """Lowercase kebab-case slug; stable identifier and Kipps tag name."""
    return _NON_SLUG.sub("-", value.strip().lower()).strip("-")


def enrollment_tag_slug(course_id: str) -> str:
    return tag_slug(f"enrolled-{course_id}")


def enrollment_tag_name(course_title: str) -> str:
    return f"Enrolled: {course_title.strip()}"


def demand_tag_slug(demand_id: str) -> str:
    return tag_slug(f"demand-{demand_id}")


def demand_tag_name(topic: str) -> str:
    return f"Demand: {topic.strip()}"
