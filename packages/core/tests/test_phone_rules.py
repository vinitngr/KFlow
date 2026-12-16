from __future__ import annotations

from kflow_core import demand_tag_name, demand_tag_slug, normalize_phone


def test_normalize_phone_treats_formatted_and_bare_numbers_as_same() -> None:
    assert normalize_phone("+91 9000000001") == "+919000000001"
    assert normalize_phone("+919000000001") == "+919000000001"
    assert normalize_phone("919000000001") == "+919000000001"
    assert normalize_phone("09000000001") == "+919000000001"
    assert normalize_phone("9000000002") == "+919000000002"
    assert normalize_phone("") == ""


def test_demand_tag_helpers_use_topic_id_and_readable_name() -> None:
    assert demand_tag_slug("Topic-123") == "demand-topic-123"
    assert demand_tag_name("  Kubernetes for developers ") == (
        "Demand: Kubernetes for developers"
    )
