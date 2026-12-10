import sys
import asyncio
from pathlib import Path
from datetime import datetime
import streamlit as st


sys.path.insert(0, str(Path.cwd()))
from agents.chat_agent import get_response
from modules.utils import update_chat_memmory, load_memmory

def load_chat_history():
    """Load the previous chats in chat window"""
    memmory = load_memmory()
    if "messages" not in st.session_state:
        st.session_state.messages = list(memmory)
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

def chat_assistant():
    # Scrollable container for chat messages
    chat_container = st.container(height=500, border=True)

    # Store messages across app reruns
    with chat_container:
        load_chat_history()
    # Accept a new message
    if prompt := st.chat_input("Type your question here..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with chat_container:
            with st.chat_message("user"):
                st.write(prompt)
        update_chat_memmory({"role": "user", "content": prompt, "datetime": datetime.now().isoformat()})
        reply = asyncio.run(get_response(prompt))
        st.session_state.messages.append({"role": "assistant", "content": reply})
        with chat_container:
            with st.chat_message("assistant"):
                st.write(reply)
        update_chat_memmory({"role": "assistant", "content": reply, "datetime": datetime.now().isoformat()})