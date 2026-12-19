from __future__ import annotations

import json

import streamlit as st

from frontend.ui import empty_state, page_header


def _doc_map(service):
    return {d["filename"]: int(d["id"]) for d in service.db.list_documents(status="ready")}


def render(service) -> None:
    page_header("Exam Preparation", "Build exam questions, take mock tests, and plan revision.")
    doc_map = _doc_map(service)
    if not doc_map:
        empty_state("No processed documents", "Upload and process PDFs first.")
        return

    tabs = st.tabs(["Important Questions", "Mock Test", "Revision Plan"])

    with tabs[0]:
        with st.container(border=True):
            selected = st.multiselect("Documents", list(doc_map.keys()), default=list(doc_map.keys())[:1], key="ep_iq_docs")
            count = st.slider("Number of questions", 5, 20, 8, key="ep_iq_count")
            if st.button("Generate important questions", type="primary", disabled=not selected):
                with st.spinner("Generating exam-focused questions..."):
                    text = service.exam_important_questions([doc_map[n] for n in selected], count=count)
                st.session_state["ep_important"] = text
                st.session_state["ep_important_docs"] = ", ".join(selected)
        if st.session_state.get("ep_important"):
            st.subheader(f"Important questions — {st.session_state.get('ep_important_docs','')}")
            st.markdown(st.session_state["ep_important"])
            st.download_button("Download questions", data=st.session_state["ep_important"], file_name="important_questions.md", mime="text/markdown")

    with tabs[1]:
        with st.container(border=True):
            selected = st.multiselect("Documents", list(doc_map.keys()), default=list(doc_map.keys())[:1], key="ep_mt_docs")
            c1, c2 = st.columns(2)
            difficulty = c1.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1, key="ep_mt_diff")
            count = c2.slider("Questions", 5, 20, 10, key="ep_mt_count")
            if st.button("Start mock test", type="primary", disabled=not selected):
                with st.spinner("Building mock test..."):
                    quiz = service.mock_test([doc_map[n] for n in selected], difficulty=difficulty, count=count)
                st.session_state["ep_mock"] = {
                    "quiz": quiz,
                    "ids": [doc_map[n] for n in selected],
                    "name": ", ".join(selected),
                    "difficulty": difficulty,
                }
                st.session_state.pop("ep_mock_result", None)
                st.session_state.pop("ep_mock_answers", None)

        active = st.session_state.get("ep_mock")
        if not active:
            st.info("Generate a mock test to begin.")
        else:
            quiz = active["quiz"]
            answers = st.session_state.get("ep_mock_answers", {})
            with st.form("ep_mock_form"):
                for i, q in enumerate(quiz):
                    st.markdown(f"**Q{i+1}. {q.get('question','')}**")
                    if q.get("type") in {"mcq", "true_false"}:
                        options = q.get("options", [])
                        answers[str(i)] = st.radio(
                            "Answer", options,
                            index=options.index(answers[str(i)]) if answers.get(str(i)) in options else 0,
                            key=f"ep_q_{i}", label_visibility="collapsed",
                        )
                    else:
                        answers[str(i)] = st.text_area(
                            "Answer", value=answers.get(str(i), ""), key=f"ep_q_{i}", height=80,
                            label_visibility="collapsed",
                        )
                submitted = st.form_submit_button("Submit mock test", type="primary")
            st.session_state["ep_mock_answers"] = answers
            if submitted:
                result = service.grade_quiz(quiz, answers)
                st.session_state["ep_mock_result"] = result
                service.db.save_quiz_result(
                    document_id=active["ids"][0] if len(active["ids"]) == 1 else None,
                    document_name=active["name"], difficulty=active["difficulty"],
                    total_questions=result["total"], correct_answers=result["correct"], score=result["score"],
                    quiz=quiz, answers=answers,
                )
            result = st.session_state.get("ep_mock_result")
            if result:
                c1, c2, c3 = st.columns(3)
                c1.metric("Score", f"{result['score']:.0f}%")
                c2.metric("Correct", f"{result['correct']}/{result['total']}")
                c3.metric("Difficulty", active["difficulty"])
                for d in result["details"]:
                    icon = "✅" if d["is_correct"] else "❌"
                    with st.expander(f"{icon} Q{d['index']+1}: {str(d['question'])[:70]}"):
                        st.write(f"**Your answer:** {d['user_answer']}")
                        st.write(f"**Correct answer:** {d['correct_answer']}")
                        st.info(d.get("explanation", ""))
                st.download_button(
                    "Export mock test result",
                    data=json.dumps({"quiz": quiz, "answers": answers, "result": result}, indent=2, ensure_ascii=False),
                    file_name="mock_test_result.json", mime="application/json",
                )

    with tabs[2]:
        st.subheader("Suggested revision plan")
        ready = service.db.list_documents(status="ready")
        plan = []
        for i, doc in enumerate(ready[:6], start=1):
            plan.append(
                f"{i}. **{doc['filename']}** — {doc.get('page_count', 0)} pages, {doc.get('chunk_count', 0)} indexed chunks. "
                "Read the generated summary, review flashcards, then take a short quiz."
            )
        if plan:
            st.markdown("\n\n".join(plan))
        else:
            st.info("No ready documents to plan.")
        st.markdown(
            """
            **Daily loop**
            1. Ask 5 questions in AI Study Chat and check citations.
            2. Review 10 flashcards; mark weak cards for repeat.
            3. Take one quiz and note the lowest-scoring topic.
            4. Ask Concept Explainer about that topic.
            """
        )
        if st.button("Generate exam questions for all documents"):
            with st.spinner("Generating..."):
                text = service.exam_important_questions(list(doc_map.values()), count=12)
            st.markdown(text)
