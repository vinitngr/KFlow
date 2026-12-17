"""Batch session calendar helpers.

Shared by batch schedule progress and learner progress/status recomputation so
both agree on which session dates exist and which have already been held.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from kflow_db import CourseBatch


def js_weekday(day: date) -> int:
    """JS Date#getDay(): 0=Sunday..6=Saturday; Python Monday=0."""
    return (day.weekday() + 1) % 7


def _holiday_dates(batch: CourseBatch) -> set[date]:
    dates: set[date] = set()
    for item in batch.holidays or []:
        if not isinstance(item, dict):
            continue
        value = item.get("date")
        if isinstance(value, date):
            dates.add(value)
        elif isinstance(value, str):
            try:
                dates.add(date.fromisoformat(value[:10]))
            except ValueError:
                continue
    return dates


def _session_time(batch: CourseBatch) -> tuple[int, int] | None:
    if not batch.start_time:
        return None
    try:
        hour, minute = [int(part) for part in batch.start_time.split(":", 1)]
    except ValueError:
        return None
    return hour, minute


def _batch_timezone(batch: CourseBatch) -> ZoneInfo | None:
    if not batch.timezone:
        return None
    try:
        return ZoneInfo(batch.timezone)
    except ZoneInfoNotFoundError:
        return None


def scheduled_session_dates(batch: CourseBatch) -> list[date]:
    """Every session date from start_date to end_date, skipping off days and
    holidays. Empty when the batch has no usable calendar."""
    start = batch.start_date
    end = batch.end_date
    if start is None or end is None or not batch.days:
        return []
    days = set(batch.days)
    holidays = _holiday_dates(batch)
    out: list[date] = []
    current = start
    while current <= end:
        if js_weekday(current) in days and current not in holidays:
            out.append(current)
        current += timedelta(days=1)
    return out


def held_session_dates(batch: CourseBatch, reference: datetime) -> list[date]:
    """Session dates whose start time is at or before `reference`.

    `reference` may be aware (usually now) or a stored naive UTC timestamp
    (e.g. `paused_at`); comparisons happen in the batch's local wall clock.
    """
    hour_minute = _session_time(batch)
    if hour_minute is None:
        return []
    tz = _batch_timezone(batch)
    local = (reference.astimezone(tz) if tz is not None else reference.astimezone()).replace(
        tzinfo=None
    )
    hour, minute = hour_minute
    return [
        day
        for day in scheduled_session_dates(batch)
        if datetime.combine(day, time(hour=hour, minute=minute)) <= local
    ]
