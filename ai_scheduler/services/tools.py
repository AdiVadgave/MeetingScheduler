from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool

from .scheduler import find_free_slots, pick_best_slot


def describe_tools(tools: List[Any]) -> List[Dict[str, Any]]:
    """Return JSON-serializable tool metadata for debugging and sanity checks."""
    described: List[Dict[str, Any]] = []
    for t in tools:
        name = getattr(t, "name", str(t))
        schema = None
        required: List[str] | None = None

        # Prefer args_schema when available (StructuredTool)
        try:
            args_schema = getattr(t, "args_schema", None)
            if args_schema is not None:
                schema = args_schema.model_json_schema()
        except Exception:
            schema = None

        # Fall back to `.args` (many LangChain tools expose this)
        if schema is None:
            try:
                args = getattr(t, "args", None)
                if isinstance(args, dict):
                    schema = {"type": "object", "properties": args}
            except Exception:
                schema = None

        # Best-effort required keys (only if schema includes it)
        if isinstance(schema, dict):
            req = schema.get("required")
            if isinstance(req, list):
                required = [str(x) for x in req]

        described.append({"name": name, "schema": schema, "required": required})
    return described


def _parse_dt(dt: str) -> datetime:
    """Parse ISO-8601 string to naive datetime (UTC-normalised if tz-aware)."""
    parsed = datetime.fromisoformat(dt)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _to_iso(dt: datetime) -> str:
    return dt.isoformat(timespec="minutes")


def build_tools(calendar: Any) -> List[Any]:
    """Build deterministic tools bound to the provided calendar service."""

    @tool
    def get_availability(users: List[str], start: str, end: str) -> Dict[str, Any]:
        """Get busy intervals for users between start and end (ISO datetimes)."""
        try:
            schedules = calendar.get_schedule(users=users, start=start, end=end)
            return {
                "ok": True,
                "users": [u.lower() for u in users],
                "start": start,
                "end": end,
                "calendars": schedules,
            }
        except Exception as e:  # deterministic error surface
            return {"ok": False, "error": str(e)}

    @tool
    def find_best_slot(
        calendars: Dict[str, List[Dict[str, str]]],
        start: str,
        end: str,
        duration: int = 30,
    ) -> Dict[str, Any]:
        """Find common free slots across all users and pick the best (earliest) one.

        Args:
            calendars: Busy intervals per user, taken directly from get_availability result.
            start: ISO datetime string for the search window start.
            end: ISO datetime string for the search window end.
            duration: Meeting duration in minutes (default 30).
        """
        try:
            try:
                dur = int(duration)
            except (TypeError, ValueError):
                return {"ok": False, "error": f"duration must be an integer (minutes), got: {duration!r}"}

            if not isinstance(calendars, dict):
                return {"ok": False, "error": "Missing/invalid calendars. Pass the calendars object from get_availability."}
            if not start or not end:
                return {"ok": False, "error": "Missing required fields: start and end"}

            slots = find_free_slots(calendars, start, end, dur)
            best = pick_best_slot(slots)
            if best is None:
                return {
                    "ok": False,
                    "error": "No free slot found in the given window. Try a wider time range or shorter duration.",
                }
            return {"ok": True, "slot": best, "candidates": slots[:10]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @tool
    def create_meeting(
        title: str,
        participants: List[str],
        start: str,
        end: str,
    ) -> Dict[str, Any]:
        """Create a meeting and block time on participants' calendars."""
        try:
            meeting = calendar.create_meeting(title=title, participants=participants, start=start, end=end)
            return {"ok": True, "meeting": meeting}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    return [get_availability, find_best_slot, create_meeting]


def default_time_window() -> Dict[str, str]:
    """Default window: now to now+7 days."""
    now = datetime.now().replace(second=0, microsecond=0)
    end = now + timedelta(days=7)
    return {"start": _to_iso(now), "end": _to_iso(end)}
