from __future__ import annotations

import json

import streamlit as st

from frontend.ui import empty_state, page_header


def render(service) -> None:
    page_header("Quiz Generator", "Generate and score practice quizzes.")
    docs = service.db.list_documents(status="ready")
    if not docs:
        empty_state("No processed documents", "Upload and process PDFs first.")
        return
    doc_map = {d["filename"]: int(d["id"]) for d in docs}
    with st.container(border=True):
        selected = st.multiselect("Select documents", list(doc_map.keys()), default=list(doc_map.keys())[:1])
        c1,c2,c3 = st.columns(3)
        difficulty = c1.selectbox("Difficulty", ["Easy","Medium","Hard"], index=1)
        count = c2.slider("Questions", 3, 15, 5)
        types = c3.multiselect("Types", ["mcq","true_false","short_answer"], default=["mcq","true_false","short_answer"],
                               format_func=lambda x: {"mcq":"MCQ","true_false":"True/False","short_answer":"Short answer"}[x])
        if st.button("Generate quiz", type="primary", disabled=not selected or not types):
            with st.spinner("Generating quiz..."):
                quiz = service.generate_quiz_for_docs([doc_map[n] for n in selected], difficulty, count, types)
            st.session_state["active_quiz"] = {"quiz": quiz, "doc_ids": [doc_map[n] for n in selected], "doc_name": ", ".join(selected), "difficulty": difficulty}
            st.session_state.pop("quiz_answers", None); st.session_state.pop("quiz_result", None)

    active = st.session_state.get("active_quiz")
    if not active:
        return
    quiz = active["quiz"]
    answers = st.session_state.get("quiz_answers", {})
    with st.form("quiz_form"):
        for i,q in enumerate(quiz):
            st.markdown(f"**Q{i+1}. {q['question']}**")
            if q["type"] in {"mcq","true_false"}:
                options = q.get("options", [])
                answers[str(i)] = st.radio("Answer", options, key=f"q_{i}", index=options.index(answers[str(i)]) if answers.get(str(i)) in options else 0, label_visibility="collapsed")
            else:
                answers[str(i)] = st.text_area("Answer", value=answers.get(str(i),""), key=f"q_{i}", height=80, label_visibility="collapsed")
        submitted = st.form_submit_button("Submit quiz", type="primary")
    st.session_state["quiz_answers"] = answers
    if submitted:
        result = service.grade_quiz(quiz, answers)
        st.session_state["quiz_result"] = result
        service.db.save_quiz_result(
            document_id=active["doc_ids"][0] if len(active["doc_ids"]) == 1 else None,
            document_name=active["doc_name"], difficulty=active["difficulty"],
            total_questions=result["total"], correct_answers=result["correct"], score=result["score"],
            quiz=quiz, answers=answers,
        )
    result = st.session_state.get("quiz_result")
    if result:
        c1,c2,c3 = st.columns(3)
        c1.metric("Score", f"{result['score']:.0f}%")
        c2.metric("Correct", f"{result['correct']}/{result['total']}")
        c3.metric("Difficulty", active["difficulty"])
        for d in result["details"]:
            icon = "✅" if d["is_correct"] else "❌"
            with st.expander(f"{icon} Q{d['index']+1}: {d['question'][:80]}"):
                st.write(f"**Your answer:** {d['user_answer']}")
                st.write(f"**Correct answer:** {d['correct_answer']}")
                st.info(d.get("explanation",""))
        st.download_button("Export results", data=json.dumps({"quiz":quiz,"answers":answers,"result":result},indent=2), file_name="quiz_results.json", mime="application/json")
