from __future__ import annotations

import streamlit as st

from frontend.ui import empty_state, page_header, source_card


def render(service) -> None:
    page_header("Concept Explainer", "Break down difficult topics using your uploaded materials.")
    docs = service.db.list_documents(status="ready")
    if not docs:
        empty_state("No processed documents", "Upload and process a PDF before explaining concepts.")
        return

    with st.container(border=True):
        concept = st.text_input("Concept or question", placeholder="e.g. What is overfitting?")
        c1, c2 = st.columns([1, 3])
        level = c1.selectbox("Explanation level", ["simple", "detailed", "exam-focused"], index=0)
        doc_map = {d["filename"]: int(d["id"]) for d in docs}
        selected = c2.multiselect("Documents to use", list(doc_map.keys()), default=list(doc_map.keys()))
        ids = [doc_map[n] for n in selected] if selected else list(doc_map.values())

        st.caption("Try:")
        chips = st.columns(3)
        suggestions = ["Main idea", "Key definitions", "Important examples", "Common mistakes", "Exam points", "Step-by-step process"]
        for i, label in enumerate(suggestions):
            if chips[i % 3].button(label, key=f"concept_chip_{i}", use_container_width=True):
                st.session_state["concept_input"] = label
                st.rerun()

        if st.button("Explain concept", type="primary", disabled=not concept.strip()):
            with st.spinner("Finding context and explaining..."):
                result = service.explain_concept(concept.strip(), doc_ids=ids, level=level)
            st.session_state["concept_result"] = result
            st.session_state["concept_text"] = concept.strip()
            st.session_state["concept_scope"] = ids

    result = st.session_state.get("concept_result")
    if not result:
        return
    st.subheader(st.session_state.get("concept_text", "Explanation"))
    st.markdown(result.get("answer", ""))
    sources = result.get("sources", [])
    if sources:
        with st.expander("Sources and citations", expanded=True):
            for i, src in enumerate(sources, start=1):
                source_card(src, i)
    else:
        st.warning("No matching source chunks were found. Try a different term or upload the relevant PDF.")
