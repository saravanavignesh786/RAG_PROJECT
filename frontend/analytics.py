from __future__ import annotations

from collections import Counter

import streamlit as st

from frontend.ui import empty_state, format_bytes, page_header, stat_card


def _by_day(rows: list[dict], key: str) -> dict[str, int]:
    counter = Counter(str(r.get(key, ""))[:10] for r in rows if r.get(key))
    return dict(sorted(counter.items())[-14:])


def render(service) -> None:
    page_header("Study Analytics", "Track documents, questions, quizzes, and revision activity.")
    stats = service.db.get_stats()
    docs = service.db.list_documents()
    quizzes = service.db.list_quiz_results(limit=50)
    sets = service.db.list_flashcard_sets()
    activity = service.db.recent_activity(200)
    messages = service.db._rows("SELECT created_at, role FROM chat_messages")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        stat_card("Documents", stats["documents"], format_bytes(stats["storage_bytes"]))
    with c2:
        stat_card("Questions", stats["questions"], "Grounded answers asked")
    with c3:
        stat_card("Avg quiz score", f"{stats['avg_quiz_score']:.0f}%", f"{stats['quizzes']} quizzes taken")
    with c4:
        stat_card("Flashcards", sum(len(s.get("cards", [])) for s in sets), f"{len(sets)} sets")

    left, right = st.columns(2)
    with left:
        st.subheader("Document status")
        statuses = Counter(d.get("status", "pending") for d in docs)
        if statuses:
            st.bar_chart(dict(statuses))
        ready = sum(1 for d in docs if d.get("status") == "ready")
        st.progress(ready / (len(docs) or 1), text=f"{ready}/{len(docs)} documents indexed")
        st.caption(f"Vector store: {service.vector_store.size} indexed chunks")
        emb = service.embedding_status()
        st.caption(f"Embeddings: {emb.get('backend')} · {emb.get('model')} · {emb.get('dimension')} dimensions")

    with right:
        st.subheader("Questions over time")
        qa = _by_day(messages, "created_at")
        if qa:
            st.bar_chart(qa)
        else:
            st.info("No questions recorded yet.")

    left2, right2 = st.columns(2)
    with left2:
        st.subheader("Quiz scores")
        scores = {str(i + 1): float(q.get("score", 0)) for i, q in enumerate(reversed(quizzes))}
        if scores:
            st.line_chart(scores)
            best = max(quizzes, key=lambda q: float(q.get("score", 0)))
            st.caption(f"Best: {best.get('document_name', 'Study material')} — {float(best.get('score', 0)):.0f}%")
        else:
            st.info("Complete a quiz to see score trends.")

    with right2:
        st.subheader("Activity mix")
        types = Counter(a.get("activity_type", "other") for a in activity)
        if types:
            st.bar_chart(dict(types))
        else:
            st.info("No activity yet.")

    st.subheader("Document storage")
    if not docs:
        empty_state("No documents", "Uploaded PDFs will be listed here.")
    else:
        for d in docs[:10]:
            with st.container(border=True):
                c = st.columns([3, 1, 1, 1])
                c[0].markdown(f"**{d['filename']}**")
                c[1].caption(f"{d.get('page_count', 0)} pages")
                c[2].caption(f"{d.get('chunk_count', 0)} chunks")
                c[3].caption(format_bytes(d.get("size_bytes", 0)))
