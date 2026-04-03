from __future__ import annotations

import os
from datetime import datetime, timedelta

import requests
import streamlit as st


TEAMS_BACKEND_URL = os.getenv("TEAMS_BACKEND_URL", "http://127.0.0.1:8001").rstrip("/")

st.set_page_config(page_title="Mock Teams Admin", page_icon="👥", layout="wide")
st.title("Mock Teams Admin UI")
st.caption("Manage users and calendar events stored in db.json")


def api_get(path: str):
    r = requests.get(f"{TEAMS_BACKEND_URL}{path}", timeout=10)
    r.raise_for_status()
    return r.json()


def api_post(path: str, payload: dict):
    r = requests.post(f"{TEAMS_BACKEND_URL}{path}", json=payload, timeout=10)
    r.raise_for_status()
    return r.json()


def api_delete(path: str):
    r = requests.delete(f"{TEAMS_BACKEND_URL}{path}", timeout=10)
    r.raise_for_status()
    return r.json()


with st.sidebar:
    st.header("Backend")
    st.write(TEAMS_BACKEND_URL)
    if st.button("Refresh"):
        st.rerun()

col1, col2 = st.columns(2)

with col1:
    st.subheader("Users")
    try:
        users_res = api_get("/users")
        users = users_res.get("users", [])
        st.write(users)
    except Exception as e:
        st.error(f"Failed to load users: {e}")
        users = []

    new_user = st.text_input("Add user", placeholder="e.g. dave")
    if st.button("Create user"):
        try:
            api_post("/users", {"username": new_user})
            st.success("User created")
            st.rerun()
        except Exception as e:
            st.error(str(e))

with col2:
    st.subheader("Calendar")
    if not users:
        st.info("Create a user first")
    else:
        selected = st.selectbox("Select user", options=users)

        try:
            cal = api_get(f"/calendar/{selected}")
            events = cal.get("events", [])
        except Exception as e:
            st.error(f"Failed to load calendar: {e}")
            events = []

        st.write("Events")
        st.dataframe(events, use_container_width=True)

        st.markdown("### Add busy event")
        start = st.text_input("Start (ISO)", value=f"{datetime.now().replace(second=0, microsecond=0).isoformat(timespec='minutes')}")
        end_default = (datetime.now().replace(second=0, microsecond=0) + timedelta(hours=1)).isoformat(timespec='minutes')
        end = st.text_input("End (ISO)", value=end_default)
        title = st.text_input("Title", value="Busy")

        if st.button("Add event"):
            try:
                api_post(f"/calendar/{selected}", {"start": start, "end": end, "title": title})
                st.success("Event added")
                st.rerun()
            except Exception as e:
                st.error(str(e))

        st.markdown("### Delete event")
        event_ids = [e.get("id") for e in events if e.get("id")]
        del_id = st.selectbox("Event id", options=event_ids) if event_ids else None
        if st.button("Delete selected event", disabled=not del_id):
            try:
                api_delete(f"/calendar/{selected}/{del_id}")
                st.success("Deleted")
                st.rerun()
            except Exception as e:
                st.error(str(e))

st.divider()
st.subheader("Availability view (simple)")
st.write(
    "This UI shows raw busy slots per user. The scheduler computes free slots by finding common gaps between busy intervals."
)
