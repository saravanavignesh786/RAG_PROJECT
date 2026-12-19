from __future__ import annotations

import streamlit as st

from backend.study_service import StudyService
from config import get_settings
from frontend import analytics, chat, concept_explainer, dashboard, documents, exam_prep, flashcards, history, quiz, settings as settings_page, summarizer
from frontend.ui import load_css, sidebar_brand

st.set_page_config(page_title="RAG Study Assistant", page_icon="📚", layout="wide", initial_sidebar_state="expanded")


@st.cache_resource(show_spinner=False)
def get_service() -> StudyService:
    return StudyService()


def apply_theme(theme: str) -> None:
    if theme != "dark":
        return
    st.markdown(
        """<style>:root{--bg:#0f1724;--surface:#18243a;--surface-2:#1d2b45;--text:#e8eef8;--muted:#a9b7cc;--border:#29405f;--shadow:0 10px 30px rgba(0,0,0,.25)}
        .stApp{background:linear-gradient(180deg,#101a2b,#0f1724);color:var(--text)}
        [data-testid="stSidebar"]{background:linear-gradient(180deg,#18243a,#121c2e);border-right:1px solid var(--border)}
        .card,.source-box,.chat-assistant,.fc-face{background:var(--surface)!important;color:var(--text)}
        .chat-user{background:#223657;border-color:#35507a}.hero{border-color:#35507a}
        .small-muted,.card-subtle,.source-excerpt,.app-header p{color:var(--muted)!important}</style>""",
        unsafe_allow_html=True,
    )


PAGES = {
    "Dashboard": dashboard.render,
    "AI Study Chat": chat.render,
    "My Documents": documents.render,
    "PDF Summarizer": summarizer.render,
    "Quiz Generator": quiz.render,
    "Flashcards": flashcards.render,
    "Concept Explainer": concept_explainer.render,
    "Exam Preparation": exam_prep.render,
    "Study Analytics": analytics.render,
    "Chat History": history.render,
    "Settings": settings_page.render,
}


def main() -> None:
    settings = get_settings()
    service = get_service()
    service.refresh(settings)
    load_css()
    apply_theme(settings.theme)
    sidebar_brand()
    st.sidebar.divider()

    options = list(PAGES.keys())
    current = st.session_state.get("nav", "Dashboard")
    if current not in options:
        current = "Dashboard"
    nav = st.sidebar.radio("Navigate", options, index=options.index(current), label_visibility="collapsed")
    st.session_state["nav"] = nav

    st.sidebar.divider()
    st.sidebar.caption(f"LLM: {settings.provider} · {'Configured' if settings.is_configured else 'API key required'}")
    st.sidebar.caption(f"Embeddings: {settings.embedding_backend}")
    if not settings.is_configured:
        st.sidebar.warning("Add an API key in Settings to enable AI responses.")
    PAGES[nav](service)


if __name__ == "__main__":
    main()
