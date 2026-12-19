"""Pure selection rule for a human escalation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    user_id: str
    tags: frozenset[str]
    capacity: int
    open_count: int
    rating: float
    available: bool


def pick_member(candidates: list[Candidate], requested_tags: list[str]) -> str | None:
    wanted = {tag.casefold() for tag in requested_tags}
    eligible = [c for c in candidates if c.available and (c.capacity <= 0 or c.open_count < c.capacity)]
    if not eligible:
        return None

    def rank(candidate: Candidate) -> tuple[float, float, float, str]:
        matching = len(wanted & candidate.tags)
        # Skills lead; current load then rating break ties. Stable ID makes retries deterministic.
        return (-matching, candidate.open_count / max(candidate.capacity, 1) if candidate.capacity > 0 else candidate.open_count, -candidate.rating, candidate.user_id)

    return min(eligible, key=rank).user_id
