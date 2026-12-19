from __future__ import annotations

import streamlit as st

from backend.summarizer import summary_to_pdf_bytes
from frontend.ui import empty_state, page_header


def render(service) -> None:
    page_header("PDF Summarizer", "Generate summaries, key points and revision notes.")
    docs = service.db.list_documents(status="ready")
    if not docs:
        empty_state("No processed documents", "Upload and process a PDF first.")
        return
    doc_map = {f"{d['filename']} ({d.get('page_count',0)} pages)": int(d["id"]) for d in docs}
    selected = st.selectbox("Select document", list(doc_map.keys()))
    doc_id = doc_map[selected]
    mode = st.radio("Summary style", ["short", "detailed"], horizontal=True, format_func=lambda x: "Short" if x == "short" else "Detailed")
    if st.button("Generate summary", type="primary"):
        with st.spinner("Generating summary..."):
            st.session_state["summary_result"] = service.summarize_document(doc_id, mode=mode)
            st.session_state["summary_doc_id"] = doc_id
    result = st.session_state.get("summary_result")
    if not result or st.session_state.get("summary_doc_id") != doc_id:
        return
    tabs = st.tabs(["Summary", "Key points", "Revision notes", "Chapters"])
    with tabs[0]:
        st.markdown(result["summary"])
        st.download_button("Download summary PDF", data=summary_to_pdf_bytes(selected, result["summary"]), file_name="summary.pdf", mime="application/pdf")
    with tabs[1]:
        for point in result.get("key_points", []):
            st.markdown(f"- {point}")
    with tabs[2]:
        st.markdown(result.get("revision_notes",""))
        st.download_button("Download revision notes", data=result.get("revision_notes",""), file_name="revision_notes.md", mime="text/markdown")
    with tabs[3]:
        chapters = result.get("chapters", [])
        if not chapters:
            st.info("No chapter headings detected.")
        for idx, ch in enumerate(chapters):
            start = int(ch.get("page_number",1))
            end = int(chapters[idx+1]["page_number"]-1) if idx+1 < len(chapters) else int(result["document"].get("page_count",start))
            end = max(start,end)
            with st.container(border=True):
                st.markdown(f"**{ch.get('title','Chapter')}**")
                st.caption(f"Pages {start}–{end}")
                if st.button("Summarize chapter", key=f"ch_{idx}"):
                    with st.spinner("Summarizing chapter..."):
                        st.markdown(service.summarize_chapter(doc_id, ch.get("title","Chapter"), start, end, mode=mode))
