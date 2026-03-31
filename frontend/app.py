import streamlit as st
import requests

# The URL of your FastAPI backend
API_URL = "http://localhost:8000/api/v1/chat"

# 1. Configure the Web Page
st.set_page_config(page_title="PAXA Assistant", page_icon="🤖")
st.title("🤖 PAXA - Executive Assistant")
st.caption("Your multi-agent AI assistant connected to your Calendar and Inbox.")

# 2. Initialize the Session State (so the UI doesn't forget the chat on refresh)
if "messages" not in st.session_state:
    st.session_state.messages = []

# 3. Display the Chat History on the screen
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# 4. The Chat Input Box
if prompt := st.chat_input("What can I help you with today?"):
    
    # Display the user's message immediately
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Save the user's message to the UI state
    st.session_state.messages.append({"role": "user", "content": prompt})

    # 5. Talk to the FastAPI Backend
    with st.chat_message("assistant"):
        with st.spinner("PAXA is thinking..."):
            try:
                # Send the message to your backend
                response = requests.post(API_URL, params={"message": prompt})
                response.raise_for_status() # Check for errors
                
                # Extract the reply
                bot_reply = response.json()["paxa_response"]
                
                # Display the reply
                st.markdown(bot_reply)
                
                # Save PAXA's reply to the UI state
                st.session_state.messages.append({"role": "assistant", "content": bot_reply})
                
            except Exception as e:
                st.error(f"Error connecting to backend: {e}")