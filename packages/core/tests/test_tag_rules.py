from __future__ import annotations

from kflow_core import enrollment_tag_name, enrollment_tag_slug, tag_slug


def test_tag_slug_normalizes_to_kebab_case() -> None:
    assert tag_slug("  VIP Learner! ") == "vip-learner"
    assert tag_slug("already-slug") == "already-slug"


def test_enrollment_tag_slug_and_name() -> None:
    assert enrollment_tag_slug("CRS-01") == "enrolled-crs-01"
    assert enrollment_tag_name(" Advanced Go ") == "Enrolled: Advanced Go"
