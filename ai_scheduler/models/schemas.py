from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ScheduleRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Natural language scheduling request")


class MeetingDetails(BaseModel):
    id: str
    title: str
    participants: List[str]
    start: str
    end: str


class ScheduleResponse(BaseModel):
    success: bool
    message: str
    meeting: Optional[MeetingDetails] = None
    debug: Optional[Dict[str, Any]] = None
