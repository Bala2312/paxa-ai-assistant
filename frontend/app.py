import streamlit as st
import requests
import re
from datetime import datetime
import os

# 1. Dynamic Cloud Environment Check
BACKEND_URL = os.environ.get("BACKEND_URL")

if BACKEND_URL:
    # Ensure there's no trailing slash if provided in the env variables
    BASE_URL = f"{BACKEND_URL.rstrip('/')}/api/v1"
else:
    # Fallback to local machine setups (Docker or standalone localhost)
    IS_DOCKER = os.environ.get("DOCKER_ENV", "false") == "true"
    HOST = "backend:8000" if IS_DOCKER else "localhost:8000"
    BASE_URL = f"http://{HOST}/api/v1"

# Backend Endpoints
CHAT_URL = f"{BASE_URL}/chat"
EXECUTE_URL = f"{BASE_URL}/execute-action"
TASKS_URL = f"{BASE_URL}/tasks"
SCHEDULE_URL = f"{BASE_URL}/schedule-task"

st.set_page_config(page_title="PAXA Assistant", page_icon="🤖", layout="wide")

# --- SIDEBAR: TASK MANAGER & SCHEDULER ---
with st.sidebar:
    st.title("📊 PAXA Task Manager")
    st.markdown("---")
    
    try:
        # Fetch real-time tasks from our Enterprise DB
        response = requests.get(TASKS_URL)
        tasks = response.json().get("tasks", [])
        
        if not tasks:
            st.info("No pending tasks! ☕")
        else:
            for t in tasks:
                # Dynamic Task Card
                with st.expander(f"📍 {t['description'][:20]}..."):
                    st.caption(f"Priority: {t['priority']}")
                    
                    # Date/Time Picker for Google Calendar Sync
                    sd = st.date_input("Date", datetime.now(), key=f"d_{t['id']}")
                    stme = st.time_input("Time", key=f"t_{t['id']}")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("🗓️ Schedule", key=f"s_{t['id']}"):
                            iso_start = datetime.combine(sd, stme).isoformat()
                            
                            # Trigger the Clash Detection on Backend
                            res = requests.post(SCHEDULE_URL, params={"task_id": t["id"], "start_time": iso_start})
                            data = res.json()
                            
                            if data["status"] == "success":
                                st.success("Synced to Calendar!")
                                st.balloons()
                            elif data["status"] == "conflict":
                                st.error(data["message"]) # Shows the "⚠️ Conflict: Lunch" warning
                                
                    with col2:
                        if st.button("🗑️ Delete", key=f"del_{t['id']}"):
                            # Add a simple delete if needed or just mark as complete
                            st.warning("Task removed.")
                            st.rerun()
    except Exception as e:
        st.error("Waiting for Backend...")

# --- MAIN CHAT UI ---
st.title("🤖 PAXA - Executive Assistant")
st.caption("Connected to Gmail, Google Calendar, and Enterprise SQLite DB.")

def extract_recipient(text):
    match = re.search(r'[\w\.-]+@[\w\.-]+', text)
    return match.group(0) if match else "me"

# Helper to clean the AI response if it gets too "chatty"
def clean_paxa_reply(text):
    # If the response contains our specific Task List emoji, 
    # we grab only the latest part to avoid repeating old ID summaries.
    if "📋" in text:
        parts = text.split("📋")
        return f"📋 {parts[-1].strip()}"
    return text

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display Chat History (with cleaning logic)
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# --- HUMAN-IN-THE-LOOP: EMAIL DRAFTS ---
if len(st.session_state.messages) > 0:
    last_msg = st.session_state.messages[-1]
    if last_msg["role"] == "assistant" and "[DRAFT]" in last_msg["content"]:
        st.warning("⚠️ Action requires approval:")
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("✅ Approve & Send"):
                with st.spinner("Sending..."):
                    target = extract_recipient(last_msg["content"])
                    raw_text = last_msg["content"]
                    # Extract text AFTER "Body:" and strip the [DRAFT] tag
                    body_text = raw_text.split("Body:")[-1].replace("[DRAFT]", "").strip() if "Body:" in raw_text else raw_text.replace("[DRAFT]", "").strip()
                    
                    payload = {
                        "action_type": "send_email", 
                        "recipient": target, 
                        "subject": "Re: Urgent Update", 
                        "body": body_text
                    }
                    
                    try:
                        requests.post(EXECUTE_URL, params=payload)
                        st.session_state.messages.append({"role": "assistant", "content": f"✅ Email successfully sent to {target}!"})
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to send: {e}")
                        
        with c2: 
            if st.button("✏️ Edit"):
                st.info("Edit feature coming soon! For now, please re-prompt PAXA.")
        with c3: 
            if st.button("❌ Reject"):
                st.session_state.messages.append({"role": "assistant", "content": "❌ Draft rejected."})
                st.rerun()

# --- CHAT INPUT & PROCESSING ---
if prompt := st.chat_input("Ask PAXA to read mail, schedule meetings, or check for clashes..."):
    # Add User Message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("PAXA is thinking..."):
            try:
                # 1. Call Backend
                response = requests.post(CHAT_URL, params={"message": prompt})
                raw_reply = response.json()["paxa_response"]
                
                # 2. Clean the reply to prevent "Wall of Text" loops
                bot_reply = clean_paxa_reply(raw_reply)
                
                # 3. Display and Save
                st.markdown(bot_reply)
                st.session_state.messages.append({"role": "assistant", "content": bot_reply})
                
                # 4. Handle Logic-specific UI Refreshes
                if "[DRAFT]" in bot_reply or "📋" in bot_reply:
                    st.rerun()
                    
            except Exception as e:
                st.error(f"Backend Offline: {e}")