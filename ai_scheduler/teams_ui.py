from __future__ import annotations
import os
import pandas as pd
from datetime import datetime, timedelta
import requests
import streamlit as st

TEAMS_BACKEND_URL = os.getenv("TEAMS_BACKEND_URL", "http://127.0.0.1:8001").rstrip("/")

st.set_page_config(page_title="Teams Calendar", page_icon="📅", layout="wide", initial_sidebar_state="collapsed")

# 1. Setting up theme dictionary based on toggle state
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False

colors_light = {
    "bg-main": "#FFFFFF",
    "bg-column": "#F5F5F5", 
    "bg-rail": "#EBEBEB",
    "text-primary": "#242424",
    "text-secondary": "#616161",
    "border-color": "#E1DFDD",
    "card-bg": "#FFFFFF",
    "hover-bg": "#F5F5F5",
    "top-bar-bg": "#4A4D9E",
    "search-bg": "rgba(255,255,255,0.2)",
    "active-border": "#5B5FC7",
    "active-text": "#5B5FC7",
}

colors_dark = {
    "bg-main": "#201F1E", # Teams Dark primary bg
    "bg-column": "#11100F", # Teams Dark main stage
    "bg-rail": "#292827", # Left rail dark
    "text-primary": "#FFFFFF",
    "text-secondary": "#C8C6C4",
    "border-color": "#484644",
    "card-bg": "#292827",
    "hover-bg": "#3B3A39",
    "top-bar-bg": "#201F1E",
    "search-bg": "rgba(255,255,255,0.1)",
    "active-border": "#7F85F5", # Lighter purple for visibility
    "active-text": "#7F85F5",
}

c = colors_dark if st.session_state.dark_mode else colors_light

TEAMS_CSS = f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Segoe+UI:wght@400;600&display=swap');
    
    html, body, [class*="css"] {{
        font-family: 'Segoe UI', system-ui, sans-serif !important;
        color: {c['text-primary']} !important;
    }}
    
    .stApp {{
        background-color: {c['bg-main']} !important;
    }}
    
    /* Hide top header, main padding */
    header {{display: none !important;}}
    .block-container {{
        padding-top: 48px !important; 
        padding-left: 68px !important; 
        padding-right: 0rem !important;
        padding-bottom: 0rem !important;
        max-width: 100% !important;
    }}
    
    /* Sidebar hide completely */
    [data-testid="stSidebar"] {{ display: none !important; }}
    
    /* Top Bar */
    .teams-top-bar {{
        position: fixed; top: 0; left: 0; right: 0; height: 48px;
        background-color: {c['top-bar-bg']}; z-index: 999999;
        display: flex; align-items: center; justify-content: center;
        color: {c['text-primary']}; font-weight: 600; font-size: 14px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        border-bottom: 1px solid {c['border-color']};
    }}

    .teams-search-bar {{
        background-color: {c['search-bg']};
        border-radius: 4px;
        width: 400px;
        height: 32px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: {c['text-secondary']};
    }}
    
    /* Left App Rail */
    .teams-left-rail {{
        position: fixed; top: 48px; left: 0; bottom: 0; width: 68px;
        background-color: {c['bg-rail']}; z-index: 999998;
        display: flex; flex-direction: column; align-items: center; padding-top: 12px;
        border-right: 1px solid {c['border-color']};
    }}
    .rail-icon {{
        width: 100%; display: flex; flex-direction: column;
        align-items: center; justify-content: center;
        color: {c['text-secondary']}; font-size: 10px; padding: 10px 0;
        cursor: pointer;
    }}
    .rail-icon.active {{
        color: {c['active-text']}; border-left: 3px solid {c['active-border']};
    }}
    .rail-icon span {{ margin-top: 4px; }}
    
    /* Streamlit columns */
    div[data-testid="column"]:nth-of-type(1) {{
        background-color: {c['bg-main']};
        border-right: 1px solid {c['border-color']};
        height: calc(100vh - 48px);
        overflow-y: auto;
        padding: 20px 16px !important;
        min-width: 250px !important;
        max-width: 250px !important;
    }}
    div[data-testid="column"]:nth-of-type(2) {{
        background-color: {c['bg-column']};
        height: calc(100vh - 48px);
        overflow-y: auto;
        padding: 32px !important;
        min-width: calc(100% - 250px) !important;
    }}
    
    /* List View Items: Hide the radio circle totally */
    div[role="radiogroup"] div[class*="radio"] {{ display: none !important; }}
    div[role="radiogroup"] div[data-testid="stMarkdownContainer"] p {{ margin-bottom: 0 !important; font-size: 14px; }}
    div.stRadio label {{ 
        background-color: transparent !important; padding: 10px 14px !important; border-radius: 4px; 
        font-weight: 400; cursor: pointer; color: {c['text-primary']} !important; margin-bottom: 2px;
    }}
    div.stRadio label:hover {{ background-color: {c['hover-bg']} !important; }}
    
    div.stRadio div[data-baseweb="radio"]:has(input:checked) label {{ 
        background-color: {c['hover-bg']} !important; 
        border-left: 3px solid {c['active-border']} !important;
        border-radius: 2px !important;
        font-weight: 600;
        box-shadow: none !important;
    }}
    
    /* Buttons */
    .stButton > button {{
        background-color: #5B5FC7 !important;
        color: white !important;
        border: none !important; border-radius: 4px !important; font-weight: 600 !important;
        padding: 4px 16px !important;
    }}
    .stButton > button:hover {{ background-color: #4f52b2 !important; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
    
    /* Forms and text colors */
    .stTextInput input,
    div[data-baseweb="select"] > div {{
        background-color: {c['card-bg']} !important;
        color: {c['text-primary']} !important;
        border: 1px solid {c['border-color']} !important;
    }}
    
    /* Selectbox Dropdown Menu (BaseWeb Popover) */
    div[data-baseweb="popover"] ul,
    div[data-baseweb="popover"] div {{
        background-color: {c['card-bg']} !important;
    }}
    div[data-baseweb="popover"] li {{
        color: {c['text-primary']} !important;
        background-color: {c['card-bg']} !important;
    }}
    div[data-baseweb="popover"] li:hover, 
    div[data-baseweb="popover"] li[aria-selected="true"] {{
        background-color: {c['hover-bg']} !important;
        color: {c['text-primary']} !important;
    }}
    
    /* Native Data Tables (st.table) */
    [data-testid="stTable"] {{
        background-color: {c['card-bg']} !important;
        border-radius: 8px;
        overflow: hidden;
        border: 1px solid {c['border-color']} !important;
        width: 100%;
    }}
    table {{
        color: {c['text-primary']} !important;
        width: 100%;
    }}
    th {{
        background-color: transparent !important;
        color: {c['text-secondary']} !important;
        border-bottom: 2px solid {c['border-color']} !important;
        font-weight: 600 !important;
        padding: 12px 16px !important;
    }}
    td {{
        border-bottom: 1px solid {c['border-color']} !important;
        padding: 12px 16px !important;
        background-color: {c['card-bg']} !important;
    }}
    tbody tr:hover td {{
        background-color: {c['hover-bg']} !important;
    }}
    
    /* Text globals */
    h1, h2, h3, h4, p, label {{ color: {c['text-primary']} !important; }}
    hr {{ border-top: 1px solid {c['border-color']} !important; }}
    
    /* Fix container gaps */
    div[data-testid="stHorizontalBlock"] {{ gap: 0rem !important; }}

</style>

<div class="teams-top-bar">
    <div class="teams-search-bar">Search accounts and calendars</div>
</div>
<div class="teams-left-rail">
    <div class="rail-icon">🔔<span>Activity</span></div>
    <div class="rail-icon">💬<span>Chat</span></div>
    <div class="rail-icon">👥<span>Teams</span></div>
    <div class="rail-icon active">📅<span style="font-weight:600">Calendar</span></div>
    <div class="rail-icon">📞<span>Calls</span></div>
</div>
"""
st.markdown(TEAMS_CSS, unsafe_allow_html=True)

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

col1, col2 = st.columns([1, 4])

with col1:
    st.markdown(f"<h3 style='margin-bottom:10px; font-size: 18px; color: {c['text-primary']};'>Settings</h3>", unsafe_allow_html=True)
    # The toggle links perfectly to st.session_state by utilizing the key parameter. Streamlit will reload on toggle.
    st.toggle("Dark mode", key="dark_mode")
    
    st.markdown(f"<hr style='margin: 15px 0; border: none; border-top: 1px solid {c['border-color']};'>", unsafe_allow_html=True)
    
    st.markdown(f"<h3 style='margin-bottom:20px; font-size: 18px; color: {c['text-primary']};'>Calendars</h3>", unsafe_allow_html=True)
    
    try:
        users_res = api_get("/users")
        users = users_res.get("users", [])
    except Exception as e:
        st.error(f"Failed to load users: {e}")
        users = []
        
    selected_user = None
    if users:
        selected_user = st.radio("Select Calendar", options=users, label_visibility="collapsed")
    else:
        st.info("No users found.")
        
    st.markdown(f"<hr style='margin: 20px 0; border: none; border-top: 1px solid {c['border-color']};'>", unsafe_allow_html=True)
    st.markdown(f"<h4 style='font-size: 14px; color: {c['text-primary']};'>Add Account</h4>", unsafe_allow_html=True)
    new_user = st.text_input("Name", placeholder="e.g. dave", label_visibility="collapsed")
    if st.button("Add", use_container_width=True):
        if new_user.strip():
            try:
                api_post("/users", {"username": new_user.strip()})
                st.rerun()
            except Exception as e:
                st.error(str(e))

with col2:
    if selected_user:
        st.markdown(f"<h2 style='margin-bottom:24px; font-size: 24px; color: {c['text-primary']};'>{selected_user.capitalize()}'s Calendar</h2>", unsafe_allow_html=True)
        
        try:
            cal = api_get(f"/calendar/{selected_user}")
            events = cal.get("events", [])
        except Exception as e:
            st.error(f"Failed to load calendar: {e}")
            events = []

        if events:
            df = pd.DataFrame(events)
            # Make dates prettier
            if "start" in df.columns:
                df["start"] = df["start"].str.replace("T", " ")
            if "end" in df.columns:
                df["end"] = df["end"].str.replace("T", " ")
            if "created_at" in df.columns:
                df["created_at"] = df["created_at"].str.replace("T", " ")
                
            st.markdown(f"<div style='border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);'>", unsafe_allow_html=True)
            st.table(df)
            st.markdown("</div>", unsafe_allow_html=True)
            
            # Hide the st.table row indexes (0, 1, 2) which Streamlit forces
            st.markdown('''
            <style>
                [data-testid="stTable"] tr th:first-child, 
                [data-testid="stTable"] tr td:first-child { 
                    display: none; 
                }
            </style>
            ''', unsafe_allow_html=True)
        else:
            st.markdown(f"<div style='background: {c['card-bg']}; padding: 40px; border-radius: 8px; text-align: center; color: {c['text-secondary']}; border: 1px solid {c['border-color']};'>No events scheduled.</div>", unsafe_allow_html=True)
            
        st.markdown("<br>", unsafe_allow_html=True)
        
        events_col1, events_col2 = st.columns(2)
        with events_col1:
            st.markdown(f"<div style='background: {c['card-bg']}; padding: 20px; border-radius: 8px; border: 1px solid {c['border-color']}; box-shadow: 0 1px 3px rgba(0,0,0,0.05); height: 100%;'>", unsafe_allow_html=True)
            st.markdown(f"<h4 style='color: {c['text-primary']};'>📅 New Meeting</h4>", unsafe_allow_html=True)
            start = st.text_input("Start (ISO)", value=f"{datetime.now().replace(second=0, microsecond=0).isoformat(timespec='minutes')}", key="start_input")
            end_default = (datetime.now().replace(second=0, microsecond=0) + timedelta(hours=1)).isoformat(timespec='minutes')
            end = st.text_input("End (ISO)", value=end_default, key="end_input")
            title = st.text_input("Title", value="Busy", key="title_input")
            if st.button("Save Event"):
                try:
                    api_post(f"/calendar/{selected_user}", {"start": start, "end": end, "title": title})
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
            st.markdown("</div>", unsafe_allow_html=True)
                    
        with events_col2:
            st.markdown(f"<div style='background: {c['card-bg']}; padding: 20px; border-radius: 8px; border: 1px solid {c['border-color']}; box-shadow: 0 1px 3px rgba(0,0,0,0.05); height: 100%;'>", unsafe_allow_html=True)
            st.markdown(f"<h4 style='color: {c['text-primary']};'>🗑️ Cancel Meeting</h4>", unsafe_allow_html=True)
            event_ids = [e.get("id") for e in events if e.get("id")]
            if event_ids:
                del_id = st.selectbox("Select Event ID", options=event_ids, label_visibility="collapsed")
                if st.button("Cancel Event"):
                    try:
                        api_delete(f"/calendar/{selected_user}/{del_id}")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            else:
                st.info("Nothing to cancel.")
            st.markdown("</div>", unsafe_allow_html=True)

    else:
        st.markdown(f"<h2 style='color: {c['text-secondary']}; font-weight: normal; margin-top: 40px;'>Select a calendar from the left to view events</h2>", unsafe_allow_html=True)
