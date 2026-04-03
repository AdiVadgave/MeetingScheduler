from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


logger = logging.getLogger(__name__)

DB_PATH = os.getenv(
    "TEAMS_DB_PATH",
    os.path.join(os.path.dirname(__file__), "db.json"),
)


def _now_iso() -> str:
    return datetime.now().replace(second=0, microsecond=0).isoformat(timespec="minutes")


def _parse_dt(s: str) -> datetime:
    """Parse ISO-8601 to naive datetime (UTC-normalised if tz-aware)."""
    try:
        parsed = datetime.fromisoformat(s)
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid datetime format '{s}'. Expected ISO-8601 e.g. 2026-04-03T09:00") from exc


def _to_iso(dt: datetime) -> str:
    return dt.replace(second=0, microsecond=0).isoformat(timespec="minutes")


class UserCreate(BaseModel):
    username: str = Field(..., min_length=1)


class CalendarEventCreate(BaseModel):
    start: str
    end: str
    title: str = "Busy"


class GetScheduleRequest(BaseModel):
    users: List[str]
    start: str
    end: str


class CreateMeetingRequest(BaseModel):
    title: str = "Meeting"
    participants: List[str]
    start: str
    end: str


class JsonDB:
    """Thread-safe JSON file database with atomic read-modify-write support."""

    def __init__(self, path: str) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._ensure_exists()

    def _ensure_exists(self) -> None:
        if os.path.exists(self._path):
            return
        os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump({"users": [], "calendars": {}}, f, indent=2)
        logger.info("Created new database at %s", self._path)

    def _read_unlocked(self) -> Dict[str, Any]:
        with open(self._path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _write_unlocked(self, data: Dict[str, Any]) -> None:
        """Atomic write: temp file + os.replace() prevents corruption on crash."""
        dir_ = os.path.dirname(self._path) or "."
        fd, tmp_path = tempfile.mkstemp(dir=dir_, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, self._path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def read(self) -> Dict[str, Any]:
        with self._lock:
            return self._read_unlocked()

    def write(self, data: Dict[str, Any]) -> None:
        with self._lock:
            self._write_unlocked(data)

    @contextmanager
    def atomic(self) -> Generator[Dict[str, Any], None, None]:
        """Hold the lock for the full read-modify-write cycle (prevents race conditions)."""
        with self._lock:
            data = self._read_unlocked()
            yield data
            self._write_unlocked(data)


app = FastAPI(title="Mock Teams Backend", version="0.1.0")
_db = JsonDB(DB_PATH)


def _norm_user(u: str) -> str:
    return u.strip().lower()


def _get_calendar(data: Dict[str, Any], username: str) -> List[Dict[str, Any]]:
    calendars = data.setdefault("calendars", {})
    return calendars.setdefault(username, [])


@app.get("/users")
def list_users() -> Dict[str, Any]:
    data = _db.read()
    return {"users": data.get("users", [])}


@app.post("/users")
def create_user(req: UserCreate) -> Dict[str, Any]:
    user = _norm_user(req.username)
    with _db.atomic() as data:
        users: List[str] = data.setdefault("users", [])
        if user in users:
            return {"ok": True, "user": user}
        users.append(user)
        data.setdefault("calendars", {}).setdefault(user, [])
    logger.info("Created user: %s", user)
    return {"ok": True, "user": user}


@app.get("/calendar/{user}")
def get_calendar(user: str) -> Dict[str, Any]:
    username = _norm_user(user)
    data = _db.read()
    cal = data.get("calendars", {}).get(username, [])
    return {"user": username, "events": cal}


@app.post("/calendar/{user}")
def add_event(user: str, req: CalendarEventCreate) -> Dict[str, Any]:
    username = _norm_user(user)

    try:
        start_dt = _parse_dt(req.start)
        end_dt = _parse_dt(req.end)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="end must be after start")

    with _db.atomic() as data:
        if username not in data.get("users", []):
            data.setdefault("users", []).append(username)
        cal = _get_calendar(data, username)
        event = {
            "id": str(uuid.uuid4()),
            "title": req.title or "Busy",
            "start": _to_iso(start_dt),
            "end": _to_iso(end_dt),
            "created_at": _now_iso(),
        }
        cal.append(event)

    logger.info("Added event to %s: %s → %s", username, event["start"], event["end"])
    return {"ok": True, "event": event}


@app.delete("/calendar/{user}/{event_id}")
def delete_event(user: str, event_id: str) -> Dict[str, Any]:
    username = _norm_user(user)
    with _db.atomic() as data:
        cal = data.get("calendars", {}).get(username, [])
        before = len(cal)
        filtered = [e for e in cal if e.get("id") != event_id]
        if len(filtered) == before:
            raise HTTPException(status_code=404, detail="event not found")
        data.setdefault("calendars", {})[username] = filtered

    logger.info("Deleted event %s from %s", event_id, username)
    return {"ok": True}


@app.post("/getSchedule")
def get_schedule(req: GetScheduleRequest) -> Dict[str, Any]:
    users = [_norm_user(u) for u in req.users]

    try:
        start_dt = _parse_dt(req.start)
        end_dt = _parse_dt(req.end)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="end must be after start")

    data = _db.read()
    calendars = data.get("calendars", {})

    result: Dict[str, List[Dict[str, str]]] = {}
    for u in users:
        events = calendars.get(u, [])
        clipped: List[Dict[str, str]] = []
        for ev in events:
            try:
                ev_s = _parse_dt(ev["start"])
                ev_e = _parse_dt(ev["end"])
            except (ValueError, KeyError):
                logger.warning("Skipping malformed event for user %s: %s", u, ev)
                continue
            if ev_e <= start_dt or ev_s >= end_dt:
                continue
            s = max(ev_s, start_dt)
            e = min(ev_e, end_dt)
            clipped.append({"start": _to_iso(s), "end": _to_iso(e)})
        result[u] = clipped

    return {"ok": True, "calendars": result}


@app.post("/createMeeting")
def create_meeting(req: CreateMeetingRequest) -> Dict[str, Any]:
    participants = [_norm_user(p) for p in req.participants]

    try:
        start_dt = _parse_dt(req.start)
        end_dt = _parse_dt(req.end)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="end must be after start")

    meeting_id = str(uuid.uuid4())
    meeting = {
        "id": meeting_id,
        "title": req.title or "Meeting",
        "participants": participants,
        "start": _to_iso(start_dt),
        "end": _to_iso(end_dt),
        "created_at": _now_iso(),
    }

    with _db.atomic() as data:
        users: List[str] = data.setdefault("users", [])
        for p in participants:
            if p not in users:
                users.append(p)
        for p in participants:
            cal = _get_calendar(data, p)
            cal.append(
                {
                    "id": meeting_id,
                    "title": meeting["title"],
                    "start": meeting["start"],
                    "end": meeting["end"],
                    "created_at": meeting["created_at"],
                    "type": "meeting",
                }
            )

    logger.info(
        "Created meeting '%s' (%s→%s) for %s",
        meeting["title"], meeting["start"], meeting["end"], participants,
    )
    return {"ok": True, "meeting": meeting}
