"""Pure demand-radar rules: topic normalization, fuzzy matching, waitlist upsert.

Matching is tuned on the pairs in `packages/core/tests/test_demand_rules.py`.
Positive sentence asks score >= 0.79, unrelated asks <= 0.44, so the merge
threshold sits at 0.6 with a wide margin on both sides.
"""

from __future__ import annotations

import re

DEMAND_STATUSES = ("detected", "considering", "building", "live")
DEMAND_INTEREST_LEVELS = ("casual", "warm", "high")

_INTEREST_RANK = {level: rank for rank, level in enumerate(DEMAND_INTEREST_LEVELS)}

MATCH_THRESHOLD = 0.6

_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "best",
        "by",
        "can",
        "class",
        "classes",
        "course",
        "courses",
        "do",
        "does",
        "find",
        "for",
        "from",
        "get",
        "good",
        "has",
        "have",
        "how",
        "i",
        "id",
        "in",
        "is",
        "it",
        "learn",
        "learning",
        "like",
        "looking",
        "me",
        "my",
        "need",
        "needed",
        "of",
        "offer",
        "on",
        "or",
        "please",
        "plz",
        "scratch",
        "searching",
        "some",
        "start",
        "starting",
        "teach",
        "the",
        "there",
        "to",
        "training",
        "want",
        "wanna",
        "we",
        "wish",
        "with",
        "would",
        "you",
        "zero",
    }
)

# Common shorthand people use in chat; replaced before tokenizing.
_SYNONYMS = {
    "k8s": "kubernetes",
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "spoken": "speak",
}

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _stem(word: str) -> str:
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is", "es")):
        return word[:-1]
    return word


def topic_tokens(value: str) -> set[str]:
    words = [word for word in _NON_ALNUM.sub(" ", value.lower()).split() if word]
    tokens: set[str] = set()
    for word in words:
        if word in _STOPWORDS:
            continue
        tokens.add(_stem(_SYNONYMS.get(word, word)))
    return tokens


def normalize_topic(value: str) -> str:
    tokens = sorted(topic_tokens(value))
    return "-".join(tokens) or _NON_ALNUM.sub("-", value.strip().lower()).strip("-")


def topic_match_score(left: str, right: str) -> float:
    """0..1 similarity. Blends containment and Jaccard so a sentence ask
    ("I want to learn kubernetes from scratch") merges with a longer topic
    ("Kubernetes for developers") while one shared generic token does not."""
    a = topic_tokens(left)
    b = topic_tokens(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    shared = len(a & b)
    if not shared:
        return 0.0
    containment = shared / min(len(a), len(b))
    jaccard = shared / len(a | b)
    return round(0.65 * containment + 0.35 * jaccard, 4)


def should_merge_topic(existing_topic: str, incoming_topic: str) -> bool:
    if normalize_topic(existing_topic) == normalize_topic(incoming_topic):
        return True
    return topic_match_score(existing_topic, incoming_topic) >= MATCH_THRESHOLD


def candidate_score(
    topic_score: float,
    *,
    existing_format: str | None = None,
    incoming_format: str | None = None,
    existing_level: str | None = None,
    incoming_level: str | None = None,
) -> float:
    """Tie-break score among topics that already passed the topic threshold.
    Preference fields only nudge the choice; they never block a merge."""
    score = topic_score
    if existing_format and incoming_format and existing_format.lower() == incoming_format.lower():
        score += 0.05
    if existing_level and incoming_level and existing_level.lower() == incoming_level.lower():
        score += 0.05
    return score


_ENTRY_MERGE_FIELDS = (
    "format",
    "level",
    "budget_min",
    "budget_max",
    "notes",
    "asked_topic",
    "source",
    "conversation_id",
)


def merge_interest_level(existing: str | None, incoming: str | None) -> str:
    """Repeated asks only move interest up: a later casual ask must not
    downgrade an earlier explicit high-interest signal."""
    current = existing if existing in _INTEREST_RANK else "casual"
    candidate = incoming if incoming in _INTEREST_RANK else None
    if candidate is None:
        return current
    return candidate if _INTEREST_RANK[candidate] > _INTEREST_RANK[current] else current


def merge_entry_fields(existing: dict, incoming: dict) -> tuple[dict, bool]:
    """Upsert rules for a repeated ask from the same learner: only non-empty
    incoming fields overwrite, so adding details never erases earlier ones."""
    merged = dict(existing)
    changed = False
    for field in _ENTRY_MERGE_FIELDS:
        value = incoming.get(field)
        if value is not None and value != "" and merged.get(field) != value:
            merged[field] = value
            changed = True
    return merged, changed
