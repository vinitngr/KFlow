from __future__ import annotations

from kflow_core import (
    ENROLLED_TAG_NAME,
    ENROLLED_TAG_SLUG,
    enrollment_batch_tag_name,
    enrollment_batch_tag_slug,
    enrollment_tag_name,
    enrollment_tag_slug,
    tag_slug,
)


def test_tag_slug_normalizes_to_kebab_case() -> None:
    assert tag_slug("  VIP Learner! ") == "vip-learner"
    assert tag_slug("already-slug") == "already-slug"


def test_enrollment_tag_slug_and_name() -> None:
    assert (ENROLLED_TAG_SLUG, ENROLLED_TAG_NAME) == ("enrolled", "Enrolled")
    assert enrollment_tag_slug("CRS-01") == "enrolled-crs-01"
    assert enrollment_tag_name(" Advanced Go ") == "Enrolled: Advanced Go"
    assert enrollment_batch_tag_slug("CRS-01-B2") == "batch-crs-01-b2"
    assert (
        enrollment_batch_tag_name(" Advanced Go ", " Evening Cohort ")
        == "Batch: Advanced Go — Evening Cohort"
    )
