from __future__ import annotations

import os
from typing import Dict, List

import requests


class TeamsApiCalendarService:
    """Calendar service that calls the Mock Teams backend over HTTP.

    This matches the interface used by the agent tools:
      - get_schedule(users, start, end) -> { user: [{start,end}, ...] }
      - create_meeting(title, participants, start, end) -> meeting dict
    """

    def __init__(self, base_url: str | None = None, *, timeout_s: float = 10.0) -> None:
        self._base_url = (base_url or os.getenv("TEAMS_BACKEND_URL", "http://127.0.0.1:8001")).rstrip("/")
        self._timeout_s = timeout_s

    def get_schedule(self, users: List[str], start: str, end: str) -> Dict[str, List[Dict[str, str]]]:
        resp = requests.post(
            f"{self._base_url}/getSchedule",
            json={"users": users, "start": start, "end": end},
            timeout=self._timeout_s,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("error", "Mock Teams getSchedule failed"))
        return data.get("calendars", {})

    def create_meeting(
        self,
        title: str,
        participants: List[str],
        start: str,
        end: str,
    ) -> Dict[str, str | List[str]]:
        resp = requests.post(
            f"{self._base_url}/createMeeting",
            json={"title": title, "participants": participants, "start": start, "end": end},
            timeout=self._timeout_s,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("error", "Mock Teams createMeeting failed"))
        return data.get("meeting")
