import streamlit as st
import requests
import re
from datetime import datetime

# Backend Endpoints
BASE_URL = "http://localhost:8000/api/v1"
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

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display Chat History
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Human-in-the-Loop Logic for Email Drafts
if len(st.session_state.messages) > 0:
    last_msg = st.session_state.messages[-1]
    if last_msg["role"] == "assistant" and "[DRAFT]" in last_msg["content"]:
        st.warning("⚠️ Action requires approval:")
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("✅ Approve & Send"):
                with st.spinner("Sending..."):
                    target = extract_recipient(last_msg["content"])
                    body = last_msg["content"].split("[DRAFT]")[-1].strip()
                    payload = {"action_type": "send_email", "recipient": target, "subject": "Re: PAXA Follow-up", "body": body}
                    requests.post(EXECUTE_URL, params=payload)
                    st.session_state.messages.append({"role": "assistant", "content": f"✅ Sent to {target}."})
                    st.rerun()
        with c2: st.button("✏️ Edit")
        with c3: st.button("❌ Reject")

# The Chat Input Box
if prompt := st.chat_input("Ask PAXA to read mail, schedule meetings, or check for clashes..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Processing..."):
            try:
                response = requests.post(CHAT_URL, params={"message": prompt})
                bot_reply = response.json()["paxa_response"]
                st.markdown(bot_reply)
                st.session_state.messages.append({"role": "assistant", "content": bot_reply})
            except Exception as e:
                st.error(f"Backend Offline: {e}")