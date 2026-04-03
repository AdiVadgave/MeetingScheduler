from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate

from .openai_config import get_azure_chat_model
from .tools import build_tools, default_time_window


SYSTEM_PROMPT = """You are an AI meeting scheduler.

Your responsibilities:
1. Extract participants, duration, and time constraints.
2. Call get_availability.
3. Call find_best_slot.
4. Call create_meeting.

Rules:
- Always check availability before scheduling.
- Default duration is 30 minutes.
- Respect working hours (09:00–18:00).
- Weekends (Saturday, Sunday) have no available slots — do not schedule on them.
- If no slot exists, inform the user clearly.

Tool usage guidance:
- If the user doesn't specify a time window, use the provided default window.
- Pass ISO-8601 datetimes (e.g., 2026-04-03T15:00).
- Participants should be lowercase usernames like abhishek, ganesh, chinmay.
- Meeting title should be short and descriptive.

Critical — find_best_slot argument names (pass as flat args, NOT nested):
- calendars: the calendars dict from get_availability result
- start: same ISO start as used in get_availability
- end: same ISO end as used in get_availability
- duration: meeting duration in minutes (integer)

Return to the user a concise result with scheduled start/end and participants.
"""


def build_agent_executor(
    calendar: Any,
    *,
    verbose: bool = True,
) -> AgentExecutor:
    llm = get_azure_chat_model(temperature=0.0)
    tools = build_tools(calendar)

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ]
    )

    agent = create_tool_calling_agent(
        llm=llm,
        tools=tools,
        prompt=prompt,
    )

    return AgentExecutor(agent=agent, tools=tools, verbose=verbose, return_intermediate_steps=True)


def run_agent(
    executor: AgentExecutor,
    user_text: str,
    *,
    debug: bool = False,
) -> Dict[str, Any]:
    """Run the agent and return a JSON-serializable response."""

    window = default_time_window()
    today_str = datetime.now().strftime("%A, %Y-%m-%d")  # e.g. "Friday, 2026-04-03"

    # We include today's exact date and the window so the model has a deterministic
    # anchor — without this, GPT-4o defaults to its training-data year for relative dates.
    input_payload = (
        f"Today is {today_str}.\n"
        "User request: "
        + user_text
        + "\n\n"
        + "Default scheduling window (use if user didn't specify): "
        + json.dumps(window)
        + "\n"
        + "Always use the current year when interpreting dates. "
        + "If user says 'tomorrow' or a weekday, interpret it relative to today above."
    )

    result = executor.invoke({"input": input_payload})

    response: Dict[str, Any] = {
        "output": result.get("output", ""),
        # Always return steps so app.py can extract meeting details;
        # they are serialized only when debug=True for the API response.
        "intermediate_steps": _serialize_steps(result.get("intermediate_steps")),
    }

    return response


def _serialize_steps(steps: Optional[Any]) -> Any:
    if steps is None:
        return None
    serialized = []
    for action, observation in steps:
        serialized.append(
            {
                "tool": getattr(action, "tool", None),
                "tool_input": getattr(action, "tool_input", None),
                "log": getattr(action, "log", None),
                "observation": observation,
            }
        )
    return serialized
