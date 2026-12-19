from __future__ import annotations

import streamlit as st

from frontend.ui import empty_state, format_bytes, hero, page_header, stat_card, status_badge


def render(service) -> None:
    page_header("Dashboard", "Your study workspace at a glance.")
    stats = service.db.get_stats()
    docs = service.db.list_documents()
    activity = service.db.recent_activity(8)
    hero("Welcome to RAG Study Assistant", "Upload PDFs, ask grounded questions, generate quizzes and flashcards, and track progress.")
    c1, c2, c3, c4 = st.columns(4)
    with c1: stat_card("Documents", stats["documents"], f"{format_bytes(stats['storage_bytes'])} indexed")
    with c2: stat_card("Questions", stats["questions"], "Across all chats")
    with c3: stat_card("Quizzes", stats["quizzes"], f"Avg {stats['avg_quiz_score']:.0f}%")
    with c4: stat_card("Flashcard sets", stats["flashcard_sets"], "Ready for revision")

    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Quick actions")
        a1, a2, a3 = st.columns(3)
        if a1.button("Upload documents", use_container_width=True):
            st.session_state["nav"] = "My Documents"; st.rerun()
        if a2.button("Ask AI tutor", use_container_width=True):
            st.session_state["nav"] = "AI Study Chat"; st.rerun()
        if a3.button("Generate quiz", use_container_width=True):
            st.session_state["nav"] = "Quiz Generator"; st.rerun()
        st.subheader("Recent documents")
        if not docs:
            empty_state("No documents yet", "Upload PDFs in My Documents to start.")
        else:
            for doc in docs[:5]:
                with st.container(border=True):
                    top = st.columns([3,1,1])
                    top[0].markdown(f"**{doc['filename']}**")
                    top[1].markdown(status_badge(doc.get("status","pending")), unsafe_allow_html=True)
                    top[2].caption(f"{doc.get('page_count',0)} pages")
                    st.caption(f"{doc.get('uploaded_at','')[:19].replace('T',' ')} · {format_bytes(doc.get('size_bytes',0))}")
    with right:
        st.subheader("Recent activity")
        if not activity:
            empty_state("No activity yet", "Your study actions will appear here.")
        else:
            for item in activity:
                with st.container(border=True):
                    st.markdown(f"**{item['title']}**")
                    st.caption(f"{item.get('activity_type','').title()} · {item.get('created_at','')[:19].replace('T',' ')}")
                    if item.get("details"):
                        st.write(item["details"])
        st.subheader("Progress")
        ready = sum(1 for d in docs if d.get("status") == "ready")
        total = len(docs) or 1
        st.progress(ready/total, text=f"{ready}/{len(docs)} documents ready")
        st.progress(min(stats["quizzes"]/10,1), text=f"{stats['quizzes']}/10 quizzes")
        st.progress(min(stats["questions"]/50,1), text=f"{stats['questions']}/50 questions")
