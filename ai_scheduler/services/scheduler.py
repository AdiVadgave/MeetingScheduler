from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import Dict, List, Tuple


def _parse_dt(dt: str) -> datetime:
    """Parse an ISO-8601 string to a naive datetime (UTC-normalised if tz-aware)."""
    parsed = datetime.fromisoformat(dt)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _to_iso(dt: datetime) -> str:
    return dt.isoformat(timespec="minutes")


def _overlaps(a_s: datetime, a_e: datetime, b_s: datetime, b_e: datetime) -> bool:
    return a_s < b_e and b_s < a_e


def _round_up_to_30(dt: datetime) -> datetime:
    """Round dt up to the next 30-minute boundary (or keep it if already on one)."""
    dt = dt.replace(second=0, microsecond=0)
    remainder = dt.minute % 30
    if remainder == 0:
        return dt
    return dt + timedelta(minutes=(30 - remainder))


def find_free_slots(
    calendars: Dict[str, List[Dict[str, str]]],
    start: str,
    end: str,
    duration_minutes: int,
) -> List[Dict[str, str]]:
    """Compute common free slots for all users.

    - Uses 30-minute increments.
    - Enforces working hours 09:00–18:00.
    - Returns candidate slots as [{"start": iso, "end": iso}, ...]
    """

    if duration_minutes <= 0:
        raise ValueError("duration_minutes must be positive")

    window_start = _parse_dt(start)
    window_end = _parse_dt(end)
    if window_end <= window_start:
        raise ValueError("end must be after start")

    work_start = time(9, 0)
    work_end = time(18, 0)

    # Normalize busy intervals
    busy_intervals: List[Tuple[datetime, datetime]] = []
    for events in calendars.values():
        for ev in events:
            busy_intervals.append((_parse_dt(ev["start"]), _parse_dt(ev["end"])))

    busy_intervals.sort(key=lambda x: x[0])

    candidates: List[Dict[str, str]] = []
    cursor = _round_up_to_30(window_start)
    duration = timedelta(minutes=duration_minutes)

    while cursor + duration <= window_end:
        day_ws = datetime.combine(cursor.date(), work_start)
        day_we = datetime.combine(cursor.date(), work_end)

        # Skip weekends: jump cursor to next Monday 09:00
        if cursor.weekday() >= 5:  # Saturday=5, Sunday=6
            days_ahead = 7 - cursor.weekday()  # Sat→2, Sun→1
            cursor = datetime.combine(
                cursor.date() + timedelta(days=days_ahead), work_start
            )
            continue

        # If outside working hours, jump to next working start
        if cursor < day_ws:
            cursor = _round_up_to_30(day_ws)
            continue
        if cursor + duration > day_we:
            # move to next day 09:00
            cursor = _round_up_to_30(datetime.combine(cursor.date() + timedelta(days=1), work_start))
            continue

        proposed_end = cursor + duration

        conflict = False
        for b_s, b_e in busy_intervals:
            # quick exit if busy starts after slot ends
            if b_s >= proposed_end:
                break
            if _overlaps(cursor, proposed_end, b_s, b_e):
                conflict = True
                break

        if not conflict:
            candidates.append({"start": _to_iso(cursor), "end": _to_iso(proposed_end)})

        cursor = cursor + timedelta(minutes=30)

    return candidates


def pick_best_slot(slots: List[Dict[str, str]]) -> Dict[str, str] | None:
    """Pick the earliest slot (already generated in ascending order)."""
    if not slots:
        return None
    return slots[0]
