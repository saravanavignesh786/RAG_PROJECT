from __future__ import annotations

import html
import json

import streamlit as st

from frontend.ui import empty_state, page_header


def _display(text: str) -> str:
    return html.escape(str(text or "")).replace("\n", "<br>")


def _active_set(service):
    set_id = st.session_state.get("fc_set_id")
    if not set_id:
        return None
    return service.db.get_flashcard_set(int(set_id))


def render(service) -> None:
    page_header("Flashcards", "Generate, flip, and track revision cards from your PDFs.")
    docs = service.db.list_documents(status="ready")
    if not docs:
        empty_state("No processed documents", "Upload and process a PDF before generating flashcards.")
        return

    tabs = st.tabs(["Generate & Study", "Saved sets", "Progress"])

    with tabs[0]:
        with st.container(border=True):
            st.subheader("Generate flashcards")
            doc_map = {d["filename"]: int(d["id"]) for d in docs}
            selected = st.multiselect("Select documents", list(doc_map.keys()), default=list(doc_map.keys())[:1])
            count = st.slider("Number of cards", 5, 30, 10)
            if st.button("Generate flashcards", type="primary", disabled=not selected):
                with st.spinner("Generating flashcards..."):
                    cards = service.generate_flashcards_for_docs([doc_map[n] for n in selected], count=count)
                if not cards:
                    st.warning("No flashcards could be generated. Try a different document.")
                else:
                    title = ", ".join(selected) if len(selected) > 1 else selected[0]
                    set_id = service.db.save_flashcard_set(
                        document_id=doc_map[selected[0]] if len(selected) == 1 else None,
                        document_name=title,
                        title=f"{title[:48]} — {len(cards)} cards",
                        cards=cards,
                    )
                    st.session_state["fc_set_id"] = set_id
                    st.session_state["fc_index"] = 0
                    st.session_state["fc_flipped"] = False
                    st.success(f"Created {len(cards)} flashcards.")
                    st.rerun()

        active = _active_set(service)
        if not active:
            st.info("Generate a set above, or choose a saved set from the Saved sets tab.")
            return

        cards = active.get("cards", [])
        if not cards:
            st.warning("This set has no cards.")
            return
        idx = int(st.session_state.get("fc_index", 0))
        idx = max(0, min(idx, len(cards) - 1))
        st.session_state["fc_index"] = idx
        card = cards[idx]
        flipped = bool(st.session_state.get("fc_flipped", False))
        progress = active.get("progress", {})
        tag = html.escape(str(card.get("tag", "General")))

        st.caption(f"{active['title']} · Card {idx + 1} of {len(cards)} · Tag: {tag}")
        front = f'<div class="fc-label">Question</div>{_display(card.get("question",""))}'
        back = f'<div class="fc-label">Answer</div>{_display(card.get("answer",""))}'
        state_class = "fc flipped" if flipped else "fc"
        st.markdown(
            f'<div class="{state_class}"><div class="fc-inner">'
            f'<div class="fc-face">{front}</div><div class="fc-face fc-back">{back}</div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        c1, c2, c3, c4 = st.columns([1, 1, 1, 2])
        if c1.button("← Previous", use_container_width=True):
            st.session_state["fc_index"] = max(0, idx - 1)
            st.session_state["fc_flipped"] = False
            st.rerun()
        if c2.button("Flip card", use_container_width=True):
            st.session_state["fc_flipped"] = not flipped
            st.rerun()
        if c3.button("Next →", use_container_width=True):
            st.session_state["fc_index"] = min(len(cards) - 1, idx + 1)
            st.session_state["fc_flipped"] = False
            st.rerun()
        if c4.button("Known ✓", use_container_width=True):
            service.db.set_flashcard_status(int(active["id"]), idx, "known")
            if idx < len(cards) - 1:
                st.session_state["fc_index"] = idx + 1
            st.session_state["fc_flipped"] = False
            st.rerun()
        if st.button("Needs review", use_container_width=True):
            service.db.set_flashcard_status(int(active["id"]), idx, "review")
            st.session_state["fc_flipped"] = True
            st.rerun()

        known = sum(1 for s in progress.values() if s == "known")
        review = sum(1 for s in progress.values() if s == "review")
        st.progress(known / len(cards), text=f"{known} known · {review} to review · {len(cards) - known - review} unseen")
        st.download_button(
            "Export cards as JSON",
            data=json.dumps(cards, indent=2, ensure_ascii=False),
            file_name="flashcards.json",
            mime="application/json",
        )

    with tabs[1]:
        sets = service.db.list_flashcard_sets()
        if not sets:
            empty_state("No saved sets", "Generated flashcard sets will appear here.")
        else:
            labels = {f"{s['title']} ({len(s.get('cards', []))} cards)": int(s["id"]) for s in sets}
            chosen = st.selectbox("Choose a set", list(labels.keys()))
            if st.button("Load set", type="primary"):
                st.session_state["fc_set_id"] = labels[chosen]
                st.session_state["fc_index"] = 0
                st.session_state["fc_flipped"] = False
                st.success("Set loaded in Generate & Study tab.")

    with tabs[2]:
        sets = service.db.list_flashcard_sets()
        if not sets:
            st.info("No progress data yet.")
        else:
            for s in sets:
                cards_n = len(s.get("cards", [])) or 1
                prog = s.get("progress", {})
                known = sum(1 for v in prog.values() if v == "known")
                with st.container(border=True):
                    st.markdown(f"**{s['title']}**")
                    st.caption(f"{s.get('created_at','')[:19].replace('T',' ')} · {s.get('document_name','')}")
                    st.progress(min(known / cards_n, 1.0), text=f"{known}/{cards_n} known")
