"""Shared Streamlit UI helpers."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from config import FRONTEND_DIR, LOGO_PATH


def load_css() -> None:
    path = FRONTEND_DIR / "styles.css"
    if path.exists():
        st.markdown(f"<style>{path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="app-header"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def hero(title: str, text: str) -> None:
    st.markdown(
        f'<div class="hero"><h2>{html.escape(title)}</h2><p>{html.escape(text)}</p></div>',
        unsafe_allow_html=True,
    )


def stat_card(title: str, value: Any, subtitle: str = "") -> None:
    st.markdown(
        f'<div class="card"><div class="card-title">{html.escape(str(title))}</div>'
        f'<div class="card-value">{html.escape(str(value))}</div>'
        f'<div class="card-subtle">{html.escape(str(subtitle))}</div></div>',
        unsafe_allow_html=True,
    )


def source_card(source: dict[str, Any], index: int | None = None) -> None:
    label = f"Source {index}: " if index is not None else ""
    meta = f"{label}{source.get('filename','Unknown')} · Page {source.get('page_number','?')} · Score {float(source.get('score',0)):.2f}"
    excerpt = html.escape(str(source.get("excerpt", "")))
    st.markdown(
        f'<div class="source-box"><div class="source-meta">{html.escape(meta)}</div>'
        f'<div class="source-excerpt">{excerpt}</div></div>',
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    status = (status or "pending").lower()
    cls = {"ready": "badge-ready", "processing": "badge-processing", "error": "badge-error", "pending": "badge-pending"}.get(status, "badge-pending")
    return f'<span class="badge {cls}">{html.escape(status.capitalize())}</span>'


def empty_state(title: str, description: str) -> None:
    st.markdown(
        f'<div class="card"><div class="card-title">{html.escape(title)}</div>'
        f'<div class="card-subtle">{html.escape(description)}</div></div>',
        unsafe_allow_html=True,
    )


def sidebar_brand() -> None:
    if LOGO_PATH.exists():
        st.sidebar.image(str(LOGO_PATH), width=72)
    st.sidebar.markdown("## RAG Study Assistant")
    st.sidebar.caption("Learn from your own documents with grounded AI.")


def format_bytes(size: int | float) -> str:
    size = float(size)
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024 or unit == "GB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"
