from __future__ import annotations

import json

import streamlit as st

from frontend.ui import empty_state, page_header, source_card


def render(service) -> None:
    page_header("Chat History", "Review, search, export, and manage previous study conversations.")
    query = st.text_input("Search chat history", placeholder="Search titles or messages")
    sessions = service.db.list_chat_sessions(query)
    if not sessions:
        empty_state("No chats found", "Ask a question in AI Study Chat to start a conversation.")
        return

    labels: dict[str, int] = {}
    for s in sessions:
        last = str(s.get("last_message") or "No messages yet").replace("\n", " ")
        labels[f"{s['title'][:54]} · {last[:42]}"] = int(s["id"])
    chosen_label = st.selectbox("Conversations", list(labels.keys()))
    session_id = labels[chosen_label]
    messages = service.db.get_chat_messages(session_id)

    meta = st.columns([1, 1, 1, 2])
    if meta[0].button("Load in chat", use_container_width=True):
        st.session_state["chat_session_id"] = session_id
        st.session_state["nav"] = "AI Study Chat"
        st.rerun()
    if meta[1].button("Clear messages", use_container_width=True):
        service.db.clear_chat_session(session_id)
        st.success("Messages cleared.")
        st.rerun()
    if meta[2].button("Delete chat", use_container_width=True):
        service.db.delete_chat_session(session_id)
        if st.session_state.get("chat_session_id") == session_id:
            st.session_state.pop("chat_session_id", None)
        st.success("Chat deleted.")
        st.rerun()
    if messages:
        export = {
            "session": next((s for s in sessions if int(s["id"]) == session_id), {}),
            "messages": messages,
        }
        meta[3].download_button(
            "Export chat JSON",
            data=json.dumps(export, indent=2, ensure_ascii=False),
            file_name=f"chat_{session_id}.json",
            mime="application/json",
            use_container_width=True,
        )

    st.divider()
    if not messages:
        empty_state("Empty conversation", "This chat session has no messages.")
        return
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("sources"):
                with st.expander("Sources and citations"):
                    for i, src in enumerate(msg["sources"], start=1):
                        source_card(src, i)
        st.caption(msg.get("created_at", "")[:19].replace("T", " "))
