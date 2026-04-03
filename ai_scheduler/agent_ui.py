from __future__ import annotations
import os
import requests
import streamlit as st

AGENT_BACKEND_URL = os.getenv("AGENT_BACKEND_URL", "http://127.0.0.1:8005").rstrip("/")

st.set_page_config(page_title="AI Scheduling Agent", page_icon="✨", layout="centered")

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Outfit', system-ui, sans-serif !important;
}

/* Stunning gradient background */
.stApp {
    background: linear-gradient(135deg, #09090b 0%, #1e1b4b 50%, #172554 100%) !important;
    background-attachment: fixed !important;
    color: #f8fafc !important;
}

/* Hide standard header */
header { display: none !important; }

/* Main container layout */
.block-container {
    padding-top: 60px !important;
    padding-bottom: 120px !important;
    max-width: 850px !important;
}

/* Cool glowing title */
h1 {
    font-weight: 800 !important;
    background: linear-gradient(to right, #60a5fa, #c084fc, #f472b6);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    text-align: center;
    margin-bottom: 10px !important;
    padding-bottom: 0px !important;
    font-size: 3.5rem !important;
    letter-spacing: -1px;
}

/* Caption */
[data-testid="stCaptionContainer"], .st-emotion-cache-16ide5f {
    text-align: center;
    color: #94a3b8 !important;
    font-size: 1.2rem !important;
    margin-bottom: 40px !important;
    font-weight: 300;
}

/* Chat Input floating glass box */
[data-testid="stChatInput"] {
    background: rgba(30, 41, 59, 0.7) !important;
    backdrop-filter: blur(16px) saturate(180%);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(255, 255, 255, 0.15) !important;
    border-radius: 30px !important;
    padding: 0px 8px !important;
    box-shadow: 0 10px 40px -10px rgba(0, 0, 0, 0.5) !important;
}

/* Eliminate Streamlit's native nested borders and background */
[data-testid="stChatInput"] > div:first-child,
[data-testid="stChatInput"] [data-baseweb="textarea"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}
[data-testid="stChatInput"] textarea {
    color: #ffffff !important;
    font-size: 1.1rem !important;
    padding-top: 14px !important;
}
[data-testid="stChatInput"] textarea::placeholder {
    color: #64748b !important;
}
[data-testid="stChatInput"] button {
    background: linear-gradient(135deg, #8b5cf6 0%, #d946ef 100%) !important;
    border-radius: 50% !important;
    padding: 8px !important;
    transition: transform 0.2s ease, box-shadow 0.2s ease !important;
}
[data-testid="stChatInput"] button:hover {
    transform: scale(1.05) !important;
    box-shadow: 0 0 15px rgba(217, 70, 239, 0.5) !important;
}
[data-testid="stChatInput"] button svg {
    fill: white !important;
    color: white !important;
}

/* Chat Messages overriding */
div[data-testid="stChatMessage"] {
    background-color: transparent !important;
    padding: 0 !important;
    margin-bottom: 30px !important;
    border: none !important;
    box-shadow: none !important;
}

/* Target the wrapper around the markdown for styling the bubble */
div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] {
    background: linear-gradient(135deg, #2563eb 0%, #7c3aed 100%) !important;
    color: white !important;
    padding: 16px 24px !important;
    border-radius: 24px 24px 6px 24px !important;
    box-shadow: 0 4px 20px rgba(124, 58, 237, 0.3) !important;
    display: inline-block;
    max-width: 85%;
    font-size: 1.05rem;
    line-height: 1.5;
}

div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stMarkdownContainer"] {
    background: rgba(255, 255, 255, 0.03) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    color: #f8fafc !important;
    padding: 18px 24px !important;
    border-radius: 24px 24px 24px 6px !important;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2) !important;
    max-width: 90%;
    font-size: 1.05rem;
    line-height: 1.6;
}

/* Hide Streamlit default border boxes and avatars */
.stChatMessage { border: none !important; background: transparent !important; }

/* Force avatar container backgrounds to be transparent so they don't have random colors */
div[data-testid="stChatMessage"] > div:first-child {
    background: transparent !important;
}
[data-testid="chatAvatarIcon-user"] svg { fill: #8b5cf6 !important; }
[data-testid="chatAvatarIcon-assistant"] svg { fill: #f472b6 !important; }

/* Debug Expander */
[data-testid="stExpander"] {
    background: rgba(0, 0, 0, 0.2) !important;
    border-radius: 12px !important;
    border: 1px solid rgba(255, 255, 255, 0.05) !important;
}
[data-testid="stExpander"] summary {
    color: #94a3b8 !important;
    font-weight: 600 !important;
}
[data-testid="stExpander"] p { color: #cbd5e1 !important; }

/* Remove Sidebar completely for Immersion */
[data-testid="stSidebar"] { display: none !important; }
[data-testid="collapsedControl"] { display: none !important; }

/* Spinner/Status */
.stSpinner > div > div {
    border-color: #f472b6 transparent transparent transparent !important;
}

/* Make links pop */
a {
    color: #60a5fa !important;
    text-decoration: none !important;
}
a:hover {
    text-decoration: underline !important;
}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

st.markdown("<h1>VendorPulse Scheduler</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; color: #94a3b8; font-size: 1.1rem; margin-bottom: 40px; font-weight: 300;'>Your intelligent, autonomous calendar orchestral system.</p>", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
    
    # Send welcome message
    st.session_state.messages.append({
        "role": "assistant",
        "content": "✨ **Welcome!** I am your AI scheduling assistant. \n\nTell me who you want to meet with and when, and I will check availability and seamlessly book the appointment."
    })

# Render chat history
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

prompt = st.chat_input("Ask me to schedule a meeting with Abhishek or Ganesh...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    assistant_text: str = ""
    with st.chat_message("assistant"):
        with st.spinner("Analyzing calendar dynamics..."):
            try:
                resp = requests.post(
                    f"{AGENT_BACKEND_URL}/schedule",
                    json={"text": prompt},
                    timeout=120,
                )
                if resp.status_code >= 400:
                    assistant_text = f"🚨 **Error {resp.status_code}:** {resp.text}"
                else:
                    data = resp.json()
                    assistant_text = data.get("message", "")

                    if data.get("debug"):
                        with st.expander("🛠️ View Agent Logic"):
                            st.json(data["debug"])

            except requests.exceptions.ConnectionError:
                assistant_text = "🚨 **Connection Error:** Could not reach the Agent Backend. Is the server running on port 8005?"
            except Exception as e:
                assistant_text = f"🚨 **Unexpected Error:** {e}"

        if assistant_text.startswith("🚨"):
            st.error(assistant_text)
        else:
            st.markdown(assistant_text)

    st.session_state.messages.append({"role": "assistant", "content": assistant_text})
