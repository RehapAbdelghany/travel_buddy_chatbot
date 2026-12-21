"""
Streamlit interface for the Travel Buddy assistant.

Run: streamlit run app.py

Switch the "User id" in the sidebar to test per-customer memory. Save an
interest as 'alice', then switch to 'bob': bob sees nothing. Switch back to
'alice' and start a NEW conversation: she still remembers, because long-term
memory outlives the thread.
"""
import uuid
import streamlit as st
from langgraph.types import Command

from graph import graph
from memory import get_preferences
from util import extract_text

st.set_page_config(page_title="Travel Buddy", page_icon="✈️")
st.title("✈️ Travel Buddy")
st.caption("A LangGraph demo: messages · short/long-term memory · human-in-the-loop · tools")


def new_thread():
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = []
    st.session_state.pending_interrupt = None


with st.sidebar:
    st.header("👤 Customer")
    user_id = st.text_input("Customer id", value=st.session_state.get("user_id", "alice"))
    if user_id != st.session_state.get("user_id"):
        st.session_state.user_id = user_id
        new_thread()
    if "thread_id" not in st.session_state:
        new_thread()

    if st.button("🔄 New conversation (same customer)"):
        new_thread()
    st.caption(f"thread_id: `{st.session_state.thread_id[:8]}…`")
    st.caption("↳ short-term memory (this chat) resets. Long-term memory below does not.")

    st.divider()
    st.subheader("🧠 Long-term memory")
    st.caption(f"What I remember about **{user_id}**, across all conversations:")
    prefs = get_preferences(user_id)
    if prefs:
        for p in prefs:
            icon = "✅" if p["sentiment"] == "likes" else "🚫"
            name = p.get("food") or p.get("topic", "")
            st.write(f"{icon} {p['sentiment']} **{name}**")
    else:
        st.caption("_Nothing saved yet — tell me where you like or dislike to go!_")
    
config = {"configurable": {"thread_id": st.session_state.thread_id}}

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])


def show_ai_reply(result: dict):
    reply = extract_text(result["messages"][-1].content)
    st.session_state.messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)


# --- Human-in-the-loop approval UI ---
if st.session_state.get("pending_interrupt"):
    payload = st.session_state.pending_interrupt
    with st.chat_message("assistant"):
        st.warning(f"🤔 **Approval needed:** {payload['message']}")
        col1, col2 = st.columns(2)
        approve = col1.button("✅ Approve & remember", use_container_width=True)
        reject = col2.button("❌ Reject", use_container_width=True)

    if approve or reject:
        result = graph.invoke(Command(resume={"approved": approve}), config=config)
        st.session_state.pending_interrupt = None
        if "__interrupt__" in result:
            st.session_state.pending_interrupt = result["__interrupt__"][0].value
        else:
            show_ai_reply(result)
        st.rerun()

else:
    user_input = st.chat_input("Ask about trips, destinations or hotels, or tell me where you like to go…")
    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.spinner("Planning…"):
            result = graph.invoke(
                {"messages": [("user", user_input)], "user_id": user_id, "search_results": []},
                config=config,
            )

        if "__interrupt__" in result:
            st.session_state.pending_interrupt = result["__interrupt__"][0].value
            st.rerun()
        else:
            show_ai_reply(result)