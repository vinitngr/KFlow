"""Learner progress and liveness rules derived from attendance."""

from __future__ import annotations

from datetime import date

# A learner with no attended session for longer than this many days is
# considered stalled while their batch is running.
STALLED_AFTER_DAYS = 7


def attendance_progress_percent(present: int, held: int) -> int:
    """Attended share of the sessions held so far, as 0–100."""
    if held <= 0:
        return 0
    return min(100, round(present / held * 100))


def learner_status(
    last_present_on: date | None,
    today: date,
    *,
    batch_started: bool,
) -> str:
    """`active` until the batch starts; after that, `stalled` when the learner
    has no attended session within the stalled window."""
    if not batch_started:
        return "active"
    if last_present_on is None:
        return "stalled"
    return "stalled" if (today - last_present_on).days > STALLED_AFTER_DAYS else "active"
