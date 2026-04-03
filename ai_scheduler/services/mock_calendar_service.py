from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List


def _parse_dt(dt: str) -> datetime:
    # ISO-8601 expected; we accept both with and without seconds.
    return datetime.fromisoformat(dt)


def _to_iso(dt: datetime) -> str:
    return dt.isoformat(timespec="minutes")


@dataclass(frozen=True)
class CalendarEvent:
    start: str
    end: str


@dataclass(frozen=True)
class Meeting:
    id: str
    title: str
    participants: List[str]
    start: str
    end: str


class MockCalendarService:
    """In-memory calendar with a Teams-like shape.

    Storage format:
        { "abhishek": [{"start": "...", "end": "..."}], ... }

    Thread-safe enough for local dev (single process) using a lock.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._busy: Dict[str, List[Dict[str, str]]] = {
            "abhishek": [],
            "ganesh": [],
            "chinmay": [],
        }
        self._meetings: Dict[str, Meeting] = {}

        # Preload some sample busy slots (local naive time in ISO format)
        # Adjust dates as needed — these are relative examples.
        now = datetime.now().replace(second=0, microsecond=0)
        today_10 = now.replace(hour=10, minute=0)
        today_11 = now.replace(hour=11, minute=0)
        today_14 = now.replace(hour=14, minute=0)
        today_15 = now.replace(hour=15, minute=0)

        self._busy["abhishek"].append({"start": _to_iso(today_10), "end": _to_iso(today_11)})
        self._busy["ganesh"].append({"start": _to_iso(today_14), "end": _to_iso(today_15)})
        self._busy["chinmay"].append({"start": _to_iso(today_10), "end": _to_iso(today_11)})

    def get_schedule(self, users: List[str], start: str, end: str) -> Dict[str, List[Dict[str, str]]]:
        """Return busy intervals for users clipped to [start, end]."""
        start_dt = _parse_dt(start)
        end_dt = _parse_dt(end)

        with self._lock:
            result: Dict[str, List[Dict[str, str]]] = {}
            for u in users:
                busy = self._busy.get(u.lower(), [])
                clipped: List[Dict[str, str]] = []
                for ev in busy:
                    ev_s = _parse_dt(ev["start"])
                    ev_e = _parse_dt(ev["end"])
                    if ev_e <= start_dt or ev_s >= end_dt:
                        continue
                    s = max(ev_s, start_dt)
                    e = min(ev_e, end_dt)
                    clipped.append({"start": _to_iso(s), "end": _to_iso(e)})
                result[u.lower()] = clipped
            return result

    def create_meeting(
        self,
        title: str,
        participants: List[str],
        start: str,
        end: str,
    ) -> Dict[str, str | List[str]]:
        """Create a meeting and mark participants as busy for that time."""
        start_dt = _parse_dt(start)
        end_dt = _parse_dt(end)
        if end_dt <= start_dt:
            raise ValueError("Meeting end must be after start")

        meeting_id = str(uuid.uuid4())
        meeting = Meeting(
            id=meeting_id,
            title=title,
            participants=[p.lower() for p in participants],
            start=_to_iso(start_dt),
            end=_to_iso(end_dt),
        )

        with self._lock:
            self._meetings[meeting_id] = meeting
            for p in meeting.participants:
                self._busy.setdefault(p, [])
                self._busy[p].append({"start": meeting.start, "end": meeting.end})

        return {
            "id": meeting.id,
            "title": meeting.title,
            "participants": meeting.participants,
            "start": meeting.start,
            "end": meeting.end,
        }
