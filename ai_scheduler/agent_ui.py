from __future__ import annotations

import os
import requests
import streamlit as st


AGENT_BACKEND_URL = os.getenv("AGENT_BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")

st.set_page_config(page_title="AI Scheduling Agent", page_icon="🗓️", layout="centered")
st.title("AI Meeting Scheduler")
st.caption("Chat with the scheduling agent (FastAPI + LangChain).")

if "messages" not in st.session_state:
    st.session_state.messages = []

# Render chat history
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

prompt = st.chat_input("Ask me to schedule a meeting...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    assistant_text: str = ""
    with st.chat_message("assistant"):
        with st.spinner("Scheduling..."):
            try:
                resp = requests.post(
                    f"{AGENT_BACKEND_URL}/schedule",
                    json={"text": prompt},
                    timeout=120,
                )
                if resp.status_code >= 400:
                    assistant_text = f"Error {resp.status_code}: {resp.text}"
                else:
                    data = resp.json()
                    assistant_text = data.get("message", "")

                    if data.get("debug"):
                        with st.expander("Debug steps"):
                            st.json(data["debug"])

            except Exception as e:
                assistant_text = f"Error: {e}"

        # Render the final message (or error) inside the bubble
        if assistant_text.startswith("Error"):
            st.error(assistant_text)
        else:
            st.markdown(assistant_text)

    st.session_state.messages.append({"role": "assistant", "content": assistant_text})

st.sidebar.header("Settings")
st.sidebar.write("Agent backend:", AGENT_BACKEND_URL)
