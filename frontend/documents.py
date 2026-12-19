from __future__ import annotations

import streamlit as st

from frontend.ui import empty_state, format_bytes, page_header, status_badge


def render(service) -> None:
    page_header("My Documents", "Upload, process, preview, and manage your study PDFs.")
    with st.container(border=True):
        st.subheader("Upload PDFs")
        uploads = st.file_uploader("Drag and drop PDF files", type=["pdf"], accept_multiple_files=True,
                                   help=f"Max {service.settings.max_file_size_mb} MB per file.")
        c1, c2 = st.columns([1,3])
        process = c1.button("Process uploads", type="primary", disabled=not uploads, use_container_width=True)
        c2.caption("Text is extracted, chunked, embedded and indexed with page numbers.")
        if process and uploads:
            progress = st.progress(0.0, text="Starting...")
            errors = []
            for i, up in enumerate(uploads, start=1):
                progress.progress((i-1)/len(uploads), text=f"Processing {up.name}...")
                result = service.ingest_upload(up.name, up.getvalue())
                if not result.get("ok"):
                    errors.append(f"{up.name}: {result.get('error')}")
                progress.progress(i/len(uploads), text=f"Finished {up.name}")
            if errors:
                st.error("Some files failed:\n- " + "\n- ".join(errors))
            else:
                st.success("All documents processed successfully.")
            st.rerun()

    docs = service.db.list_documents()
    st.subheader("Document library")
    if not docs:
        empty_state("No documents uploaded", "Upload a PDF to enable chat, summaries, quizzes and flashcards.")
        return

    search = st.text_input("Search documents", placeholder="Search filename or extracted text preview")
    filtered = docs
    if search.strip():
        q = search.lower().strip()
        filtered = [d for d in docs if q in d["filename"].lower() or q in (d.get("extracted_text_preview") or "").lower()]

    ready = [d for d in docs if d.get("status") == "ready"]
    if len(ready) >= 2:
        with st.expander("Compare two documents"):
            names = {d["filename"]: int(d["id"]) for d in ready}
            c1, c2 = st.columns(2)
            a = c1.selectbox("Document A", list(names.keys()), key="cmp_a")
            b_opts = [n for n in names if n != a]
            b = c2.selectbox("Document B", b_opts, key="cmp_b")
            if st.button("Compare documents", type="primary"):
                with st.spinner("Comparing..."):
                    st.markdown(service.compare_documents(names[a], names[b]))

    for doc in filtered:
        with st.container(border=True):
            top = st.columns([3,1,1,1,1])
            top[0].markdown(f"**{doc['filename']}**")
            top[0].caption(f"{format_bytes(doc.get('size_bytes',0))} · {doc.get('page_count',0)} pages · {doc.get('chunk_count',0)} chunks")
            top[1].markdown(status_badge(doc.get("status","pending")), unsafe_allow_html=True)
            top[2].caption(doc.get("uploaded_at","")[:19].replace("T"," "))
            if top[3].button("Preview", key=f"preview_{doc['id']}", use_container_width=True):
                st.session_state[f"show_{doc['id']}"] = not st.session_state.get(f"show_{doc['id']}", False)
            if top[4].button("Delete", key=f"delete_{doc['id']}", use_container_width=True):
                service.delete_document(int(doc["id"])); st.success("Deleted."); st.rerun()
            if doc.get("error_message"):
                st.error(doc["error_message"])
            if st.session_state.get(f"show_{doc['id']}"):
                with st.expander("Document preview", expanded=True):
                    try:
                        loaded = service.get_document_text(int(doc["id"]))
                        page_num = st.number_input("Page", 1, max(1, loaded.get("page_count",1)), 1, key=f"page_{doc['id']}")
                        page = loaded["pages"][int(page_num)-1]
                        st.caption(f"Page {page_num} · {page.get('char_count',0)} characters")
                        st.text_area("Extracted text", page.get("text") or "(No extractable text)", height=260, key=f"text_{doc['id']}_{page_num}")
                    except Exception as exc:
                        st.error(f"Preview unavailable: {exc}")
