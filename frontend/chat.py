from __future__ import annotations

import streamlit as st

from frontend.ui import empty_state, page_header, source_card


def _ensure_session(service) -> int:
    sid = st.session_state.get("chat_session_id")
    sid = service.db.ensure_chat_session(sid)
    st.session_state["chat_session_id"] = sid
    return sid


def render(service) -> None:
    page_header("AI Study Chat", "Ask grounded questions across your uploaded PDFs.")
    docs = service.db.list_documents(status="ready")
    if not docs:
        empty_state("No processed documents", "Upload and process PDFs in My Documents before chatting.")
        return

    sid = _ensure_session(service)
    doc_options = {d["filename"]: int(d["id"]) for d in docs}
    with st.sidebar.expander("Chat scope", expanded=False):
        selected_names = st.multiselect("Documents to search", options=list(doc_options.keys()), default=list(doc_options.keys()))
    # Empty selection means all documents (avoids accidental no-results).
    selected_ids = [doc_options[n] for n in selected_names] if selected_names else list(doc_options.values())

    top = st.columns([2,1,1,1])
    if top[1].button("New chat", use_container_width=True):
        st.session_state["chat_session_id"] = service.db.create_chat_session("New study chat")
        st.rerun()
    if top[2].button("Clear chat", use_container_width=True):
        service.db.clear_chat_session(sid)
        st.rerun()
    if top[3].button("Regenerate last", use_container_width=True):
        msgs = service.db.get_chat_messages(sid)
        last_user = next((m for m in reversed(msgs) if m["role"] == "user"), None)
        if last_user:
            st.session_state["pending_question"] = last_user["content"]
            if msgs and msgs[-1]["role"] == "assistant":
                keep = msgs[:-1]
                service.db.clear_chat_session(sid)
                for m in keep:
                    service.db.add_chat_message(sid, m["role"], m["content"], m.get("sources"))
            st.rerun()

    messages = service.db.get_chat_messages(sid)
    if not messages:
        st.info("Ask a question about your uploaded study materials. Answers include source citations and page numbers.")
        st.caption("Suggested questions")
        cols = st.columns(2)
        for i, q in enumerate(service.suggested_questions(selected_ids)):
            if cols[i % 2].button(q, key=f"suggest_{i}", use_container_width=True):
                st.session_state["pending_question"] = q
                st.rerun()

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("sources"):
                with st.expander("Sources and citations"):
                    for i, src in enumerate(msg["sources"], start=1):
                        source_card(src, i)

    pending = st.session_state.pop("pending_question", "")
    question = pending or st.chat_input("Ask about your PDFs...")
    if not question:
        return

    if not messages or messages[-1]["role"] != "user" or messages[-1]["content"] != question:
        service.db.add_chat_message(sid, "user", question)
        if len([m for m in service.db.get_chat_messages(sid) if m["role"] == "user"]) == 1:
            service.db.touch_chat_session(sid, title=question[:60])
    with st.chat_message("user"):
        st.markdown(question)

    history = [
        {"role": m["role"], "content": m["content"]}
        for m in service.db.get_chat_messages(sid)[-8:-1]
        if m["role"] in {"user", "assistant"}
    ]
    with st.chat_message("assistant"):
        with st.spinner("Searching documents and generating a grounded answer..."):
            result = service.ask(question, doc_ids=selected_ids, history=history, stream=True)
        sources = result.get("sources", [])
        if result.get("stream") is not None:
            answer = st.write_stream(result["stream"])
        else:
            answer = result.get("answer", "")
            st.markdown(answer)
        if sources:
            with st.expander("Sources and citations", expanded=True):
                for i, src in enumerate(sources, start=1):
                    source_card(src, i)
        followups = service.follow_up_questions(question, str(answer))
        if followups:
            st.caption("Follow-up questions")
            cols = st.columns(min(3, len(followups)))
            for i, fq in enumerate(followups):
                if cols[i % len(cols)].button(fq, key=f"follow_{i}_{len(messages)}"):
                    st.session_state["pending_question"] = fq
                    st.rerun()

    service.db.add_chat_message(sid, "assistant", str(answer), sources)
    st.rerun()
