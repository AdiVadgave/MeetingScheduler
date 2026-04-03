"""
Comprehensive tests for services/scheduler.py

Run with:
    pytest tests/ -v
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from services.scheduler import find_free_slots, pick_best_slot


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="minutes")


def _next_weekday(weekday: int, base: datetime | None = None) -> datetime:
    """Return the next datetime that falls on *weekday* (Mon=0 … Sun=6), >= base."""
    base = (base or datetime.now()).replace(hour=0, minute=0, second=0, microsecond=0)
    days_ahead = (weekday - base.weekday()) % 7 or 7
    return base + timedelta(days=days_ahead)


def _monday_window(hour_start: int = 9, hour_end: int = 11, weeks_ahead: int = 1) -> tuple[str, str]:
    """Return (start_iso, end_iso) on the next Monday's working hours."""
    monday = _next_weekday(0)  # 0 = Monday
    # Ensure at least 1 week ahead to avoid edge cases when running on Monday
    monday += timedelta(weeks=weeks_ahead - 1)
    start = monday.replace(hour=hour_start, minute=0)
    end = monday.replace(hour=hour_end, minute=0)
    return _iso(start), _iso(end)


# ---------------------------------------------------------------------------
# find_free_slots — happy path
# ---------------------------------------------------------------------------

class TestFindFreeSlotsHappyPath:

    def test_basic_single_blocked_slot(self) -> None:
        """First 30-min slot at 09:00 is free; abhishek is busy 09:30–10:00."""
        start_str, end_str = _monday_window(9, 11)
        start_dt = datetime.fromisoformat(start_str)
        calendars = {
            "abhishek": [
                {"start": _iso(start_dt + timedelta(minutes=30)),
                 "end": _iso(start_dt + timedelta(minutes=60))},
            ],
            "ganesh": [],
        }
        slots = find_free_slots(calendars, start_str, end_str, 30)
        best = pick_best_slot(slots)
        assert best is not None
        assert best["start"].endswith("09:00"), f"Expected 09:00 slot, got {best['start']}"

    def test_empty_calendars_returns_all_slots(self) -> None:
        """No busy intervals → every 30-min slot in the window is free."""
        start_str, end_str = _monday_window(9, 11)  # 2-hour window = 4 slots
        slots = find_free_slots({}, start_str, end_str, 30)
        assert len(slots) == 4

    def test_60_minute_meeting(self) -> None:
        """Abhishek busy 09:30–10:30; first free 60-min slot must start at 10:30."""
        start_str, end_str = _monday_window(9, 12)
        start_dt = datetime.fromisoformat(start_str)
        calendars = {
            "abhishek": [
                {"start": _iso(start_dt + timedelta(minutes=30)),
                 "end": _iso(start_dt + timedelta(minutes=90))},
            ],
        }
        slots = find_free_slots(calendars, start_str, end_str, 60)
        assert len(slots) > 0
        assert slots[0]["start"].endswith("10:30"), f"Unexpected first slot: {slots[0]['start']}"

    def test_slots_are_on_30_min_boundaries(self) -> None:
        start_str, end_str = _monday_window(9, 12)
        slots = find_free_slots({}, start_str, end_str, 30)
        for slot in slots:
            minute = datetime.fromisoformat(slot["start"]).minute
            assert minute in (0, 30), f"Non-boundary slot: {slot['start']}"


# ---------------------------------------------------------------------------
# find_free_slots — no-slot scenarios
# ---------------------------------------------------------------------------

class TestFindFreeSlotsNoSlot:

    def test_all_users_fully_blocked(self) -> None:
        """Entire window is blocked for both users → no candidates."""
        start_str, end_str = _monday_window(9, 11)
        calendars = {
            "abhishek": [{"start": start_str, "end": end_str}],
            "ganesh":   [{"start": start_str, "end": end_str}],
        }
        slots = find_free_slots(calendars, start_str, end_str, 30)
        assert slots == []

    def test_multi_user_staggered_conflict(self) -> None:
        """Abhishek, Ganesh, Chinmay together cover the full window with no overlap-free gap."""
        start_str, end_str = _monday_window(9, 12)
        start_dt = datetime.fromisoformat(start_str)
        calendars = {
            "abhishek": [{"start": _iso(start_dt),
                       "end":   _iso(start_dt + timedelta(hours=1))}],
            "ganesh":   [{"start": _iso(start_dt + timedelta(hours=1)),
                       "end":   _iso(start_dt + timedelta(hours=2))}],
            "chinmay": [{"start": _iso(start_dt + timedelta(hours=2)),
                       "end":   _iso(start_dt + timedelta(hours=3))}],
        }
        slots = find_free_slots(calendars, start_str, end_str, 30)
        assert slots == []

    def test_duration_exceeds_window(self) -> None:
        """90-minute meeting cannot fit inside 1-hour window."""
        start_str, end_str = _monday_window(9, 10)  # 1 hour
        slots = find_free_slots({}, start_str, end_str, 90)
        assert slots == []


# ---------------------------------------------------------------------------
# find_free_slots — working-hours enforcement
# ---------------------------------------------------------------------------

class TestWorkingHoursEnforcement:

    def test_slots_respect_09_00_lower_bound(self) -> None:
        """Window starting before 09:00 should yield no slot before 09:00."""
        start_str, end_str = _monday_window(7, 11)
        slots = find_free_slots({}, start_str, end_str, 30)
        for slot in slots:
            start_hour = datetime.fromisoformat(slot["start"]).hour
            assert start_hour >= 9, f"Pre-09:00 slot found: {slot['start']}"

    def test_slots_respect_18_00_upper_bound(self) -> None:
        """No slot should end after 18:00."""
        start_str, end_str = _monday_window(17, 19)
        slots = find_free_slots({}, start_str, end_str, 30)
        for slot in slots:
            end_dt = datetime.fromisoformat(slot["end"])
            assert (end_dt.hour, end_dt.minute) <= (18, 0), \
                f"Post-18:00 slot found: {slot['end']}"

    def test_window_entirely_outside_working_hours(self) -> None:
        """Window 19:00–20:00 → zero slots."""
        start_str, end_str = _monday_window(19, 20)
        slots = find_free_slots({}, start_str, end_str, 30)
        assert slots == []


# ---------------------------------------------------------------------------
# find_free_slots — weekend exclusion
# ---------------------------------------------------------------------------

class TestWeekendExclusion:

    def test_saturday_window_returns_no_slots(self) -> None:
        """Scheduler must skip Saturdays; Saturday-only window yields empty."""
        saturday = _next_weekday(5)  # 5 = Saturday
        sat_start = saturday.replace(hour=9, minute=0)
        sat_end   = saturday.replace(hour=17, minute=0)
        slots = find_free_slots({}, _iso(sat_start), _iso(sat_end), 30)
        assert slots == [], f"Saturday slots unexpectedly returned: {slots}"

    def test_sunday_window_returns_no_slots(self) -> None:
        sunday = _next_weekday(6)  # 6 = Sunday
        sun_start = sunday.replace(hour=9, minute=0)
        sun_end   = sunday.replace(hour=17, minute=0)
        slots = find_free_slots({}, _iso(sun_start), _iso(sun_end), 30)
        assert slots == [], f"Sunday slots unexpectedly returned: {slots}"

    def test_window_spanning_weekend_skips_to_monday(self) -> None:
        """Friday 17:00 → Monday 10:00 window: slots on Fri evening are valid,
        but there must be ZERO slots on Saturday or Sunday."""
        friday = _next_weekday(4)  # 4 = Friday
        monday = friday + timedelta(days=3)
        fri_start = friday.replace(hour=17, minute=0)
        mon_end   = monday.replace(hour=10, minute=0)
        slots = find_free_slots({}, _iso(fri_start), _iso(mon_end), 30)
        for slot in slots:
            dt = datetime.fromisoformat(slot["start"])
            assert dt.weekday() < 5, f"Weekend slot returned: {slot['start']}"
            # Valid dates are only Friday or Monday — never Sat/Sun
            assert dt.date() in (friday.date(), monday.date()), \
                f"Slot on unexpected date: {slot['start']}"

    def test_no_slot_lands_on_weekend(self) -> None:
        """7-day window starting on Sunday: no returned slot should be on a weekend."""
        sunday = _next_weekday(6)
        sun_start = sunday.replace(hour=9, minute=0)
        sun_end   = sun_start + timedelta(days=7)
        slots = find_free_slots({}, _iso(sun_start), _iso(sun_end), 30)
        for slot in slots:
            assert datetime.fromisoformat(slot["start"]).weekday() < 5, \
                f"Weekend slot found: {slot['start']}"


# ---------------------------------------------------------------------------
# find_free_slots — validation errors
# ---------------------------------------------------------------------------

class TestValidationErrors:

    def test_zero_duration_raises(self) -> None:
        start_str, end_str = _monday_window(9, 11)
        with pytest.raises(ValueError, match="positive"):
            find_free_slots({}, start_str, end_str, 0)

    def test_negative_duration_raises(self) -> None:
        start_str, end_str = _monday_window(9, 11)
        with pytest.raises(ValueError, match="positive"):
            find_free_slots({}, start_str, end_str, -30)

    def test_end_before_start_raises(self) -> None:
        start_str, end_str = _monday_window(9, 11)
        with pytest.raises(ValueError, match="end must be after start"):
            find_free_slots({}, end_str, start_str, 30)  # intentionally swapped

    def test_end_equals_start_raises(self) -> None:
        start_str, _ = _monday_window(9, 11)
        with pytest.raises(ValueError, match="end must be after start"):
            find_free_slots({}, start_str, start_str, 30)


# ---------------------------------------------------------------------------
# pick_best_slot
# ---------------------------------------------------------------------------

class TestPickBestSlot:

    def test_returns_none_on_empty_list(self) -> None:
        assert pick_best_slot([]) is None

    def test_returns_first_slot(self) -> None:
        slots = [
            {"start": "2026-04-07T09:00", "end": "2026-04-07T09:30"},
            {"start": "2026-04-07T09:30", "end": "2026-04-07T10:00"},
        ]
        assert pick_best_slot(slots) == slots[0]

    def test_single_slot(self) -> None:
        slot = {"start": "2026-04-07T09:00", "end": "2026-04-07T09:30"}
        assert pick_best_slot([slot]) == slot
