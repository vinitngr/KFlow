from __future__ import annotations

from kflow_core import (
    MATCH_THRESHOLD,
    candidate_score,
    normalize_topic,
    should_merge_topic,
    topic_match_score,
    merge_entry_fields,
    merge_interest_level,
)

POSITIVE_PAIRS = [
    ("Kubernetes for developers", "I want to learn Kubernetes from scratch"),
    ("Kubernetes for developers", "do you have a k8s course?"),
    ("Spoken English for interviews", "can you offer a spoken english class"),
    ("Advanced Rust: async & systems", "rust async systems course please"),
    ("Excel & Power BI for finance teams", "excel for finance"),
    ("Go for Backend", "go backend"),
]

NEGATIVE_PAIRS = [
    ("Kubernetes for developers", "Spoken English for interviews"),
    ("Go for Backend", "Rust async systems"),
    ("Python for data science", "Python web development"),
    ("Excel & Power BI for finance teams", "UI UX design"),
    ("Graphic design basics", "UI UX design"),
    ("Spoken English for interviews", "Public speaking for founders"),
]


def test_normalize_topic_strips_filler_words() -> None:
    assert normalize_topic("Kubernetes for developers") == "developer-kubernetes"
    assert normalize_topic("Course: Kubernetes course") == "kubernetes"


def test_positive_sentence_asks_score_above_threshold() -> None:
    for existing, incoming in POSITIVE_PAIRS:
        score = topic_match_score(existing, incoming)
        assert score >= MATCH_THRESHOLD, (existing, incoming, score)
        assert should_merge_topic(existing, incoming), (existing, incoming)


def test_negative_pairs_stay_below_threshold() -> None:
    for existing, incoming in NEGATIVE_PAIRS:
        score = topic_match_score(existing, incoming)
        assert score < MATCH_THRESHOLD, (existing, incoming, score)
        assert not should_merge_topic(existing, incoming)


def test_matrix_has_a_wide_margin_around_threshold() -> None:
    lowest_positive = min(topic_match_score(a, b) for a, b in POSITIVE_PAIRS)
    highest_negative = max(topic_match_score(a, b) for a, b in NEGATIVE_PAIRS)
    assert lowest_positive >= 0.79
    assert highest_negative <= 0.44
    assert highest_negative < MATCH_THRESHOLD < lowest_positive


def test_preference_fields_only_tie_break_matched_topics() -> None:
    base = candidate_score(0.8)
    boosted = candidate_score(
        0.8, existing_format="Online", incoming_format="online", existing_level="Beginner", incoming_level="Beginner"
    )
    assert boosted > base
    assert candidate_score(0.3, existing_format="Online", incoming_format="Online") < MATCH_THRESHOLD


def test_interest_level_only_moves_up() -> None:
    assert merge_interest_level(None, None) == "casual"
    assert merge_interest_level(None, "warm") == "warm"
    assert merge_interest_level("casual", "high") == "high"
    assert merge_interest_level("high", "casual") == "high"
    assert merge_interest_level("warm", None) == "warm"


def test_entry_merge_overwrites_only_provided_fields() -> None:
    existing = {
        "format": "Online",
        "level": None,
        "budget_min": 5000,
        "budget_max": None,
        "notes": "first ask",
        "asked_topic": "Kubernetes",
        "source": "kipps",
        "conversation_id": "c1",
    }
    merged, changed = merge_entry_fields(
        existing,
        {
            "format": "Remote live",
            "level": "Beginner",
            "budget_min": None,
            "budget_max": 12000,
            "notes": "",
            "asked_topic": "Kubernetes",
            "source": "kipps",
            "conversation_id": "c1",
        },
    )
    assert changed
    assert merged["format"] == "Remote live"
    assert merged["level"] == "Beginner"
    assert merged["budget_min"] == 5000
    assert merged["budget_max"] == 12000
    assert merged["notes"] == "first ask"


def test_entry_merge_reports_no_change_on_identical_repeat() -> None:
    existing = {"format": "Online", "level": None, "budget_min": None, "budget_max": None, "notes": None, "asked_topic": "Kubernetes", "source": "kipps", "conversation_id": None}
    _, changed = merge_entry_fields(existing, {"format": "Online", "level": None, "budget_min": None, "budget_max": None, "notes": None, "asked_topic": "Kubernetes", "source": "kipps", "conversation_id": None})
    assert not changed
