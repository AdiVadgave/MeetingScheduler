from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

from models.schemas import MeetingDetails, ScheduleRequest, ScheduleResponse
from services.agent import build_agent_executor, run_agent
from services.tools import build_tools, describe_tools

load_dotenv()

_calendar: Any = None
_executor = None


def _make_calendar() -> Any:
    """Return the calendar service based on env flag.

    Set USE_MOCK_CALENDAR=true to use the in-memory mock (no teams_backend needed).
    Default: TeamsApiCalendarService (calls teams_backend on port 8001).
    """
    if os.getenv("USE_MOCK_CALENDAR", "false").lower() in {"1", "true", "yes"}:
        from services.mock_calendar_service import MockCalendarService  # noqa: PLC0415

        return MockCalendarService()

    from services.teams_api_calendar_service import TeamsApiCalendarService  # noqa: PLC0415

    return TeamsApiCalendarService()


def _validate_tool_schema(calendar: Any) -> None:
    """Sanity-check the find_best_slot schema so stale code is caught at startup."""
    tools = build_tools(calendar)
    tool_meta = {t["name"]: t for t in describe_tools(tools)}
    fbs = tool_meta.get("find_best_slot")
    if not fbs or not isinstance(fbs.get("schema"), dict):
        raise RuntimeError("Tool schema missing for find_best_slot; cannot start safely")

    props = set((fbs["schema"].get("properties") or {}).keys())
    expected = {"calendars", "start", "end"}
    if not expected.issubset(props):
        raise RuntimeError(
            "Stale/incorrect tool schema for find_best_slot. "
            f"Expected properties to include {expected}. Got: {props}"
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _calendar, _executor
    import asyncio
    _calendar = _make_calendar()
    _executor = build_agent_executor(_calendar, verbose=True)
    _validate_tool_schema(_calendar)
    try:
        yield
    except asyncio.CancelledError:
        pass
    except KeyboardInterrupt:
        pass


app = FastAPI(title="AI Meeting Scheduler", version="0.1.0", lifespan=lifespan)


@app.get("/debug/tools")
def debug_tools() -> Dict[str, object]:
    """Return the current tool schemas from the running agent process."""
    tools = build_tools(_calendar)
    return {"tools": describe_tools(tools)}


def _extract_meeting(steps: Any) -> Optional[MeetingDetails]:
    """Pull the created meeting dict out of serialized intermediate agent steps.

    steps is a list of dicts produced by _serialize_steps:
        [{"tool": ..., "tool_input": ..., "log": ..., "observation": ...}, ...]
    """
    if not steps:
        return None
    for step in steps:
        if not isinstance(step, dict):
            continue
        if step.get("tool") != "create_meeting":
            continue
        observation = step.get("observation")
        # observation may arrive as a JSON string or already be a dict
        if isinstance(observation, str):
            try:
                observation = json.loads(observation)
            except (ValueError, TypeError):
                continue
        if isinstance(observation, dict) and observation.get("ok"):
            m = observation.get("meeting")
            if m and isinstance(m, dict):
                try:
                    return MeetingDetails(**m)
                except Exception:
                    pass
    return None


@app.post("/schedule", response_model=ScheduleResponse)
def schedule(req: ScheduleRequest) -> JSONResponse:
    global _executor
    if _executor is None:
        raise HTTPException(status_code=500, detail="Agent not initialized")

    debug = os.getenv("SCHEDULER_DEBUG", "false").lower() in {"1", "true", "yes"}

    try:
        agent_result = run_agent(_executor, req.text, debug=debug)

        intermediate = agent_result.get("intermediate_steps")
        meeting = _extract_meeting(intermediate)

        resp = ScheduleResponse(
            success=True,
            message=agent_result.get("output", ""),
            meeting=meeting,
            debug={"steps": intermediate} if debug else None,
        )

        return JSONResponse(status_code=200, content=resp.model_dump())

    except RuntimeError as e:
        # Azure config missing or similar
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
