"""Summaries, key points, chapter detection, PDF export."""

from __future__ import annotations

import io
import re
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from backend.llm import LLMError, chat_completion


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def detect_chapters(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chapters: list[dict[str, Any]] = []
    pattern = re.compile(r"^(?:chapter\s+\d+[\.:)\- ]+.+|(?:\d+\.)+\s+.+|[A-Z][A-Z0-9 \-]{6,})$", re.IGNORECASE)
    for page in pages:
        page_num = int(page.get("page_number") or 0)
        for line in (page.get("text") or "").splitlines():
            line = line.strip()
            if not (6 <= len(line) <= 120) or not pattern.match(line):
                continue
            title = re.sub(r"\s+", " ", line).strip(" -:")
            if not any(c["title"].lower() == title.lower() for c in chapters):
                chapters.append({"title": title, "page_number": page_num})
    if not chapters:
        total = len(pages)
        step = max(1, total // 5) if total else 1
        for i in range(0, total, step):
            p = pages[i]
            chapters.append({"title": f"Section starting at page {p.get('page_number', i+1)}", "page_number": int(p.get("page_number", i+1))})
    return chapters[:20]


def _llm(system: str, user: str, max_tokens: int = 1400) -> str:
    try:
        return chat_completion(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.2, max_tokens=max_tokens,
        )
    except LLMError as exc:
        return f"Unable to generate content: {exc}"


def summarize_text(text: str, *, mode: str = "detailed", title: str = "Document") -> str:
    text = _clean(text)
    if not text:
        return "No text available to summarize."
    style = "short, exam-focused summary" if mode == "short" else "detailed, structured study summary"
    return _llm(
        "You are an expert academic summarizer faithful to the provided material.",
        f"Create a {style} for '{title}' with headings and key points. Do not invent facts.\n\nText:\n{text[:12000]}",
    )


def extract_important_points(text: str, limit: int = 8) -> list[str]:
    text = _clean(text)
    if not text:
        return []
    raw = _llm("Extract key study points. Return a plain bullet list.", f"Extract {limit} important study points:\n\n{text[:10000]}", max_tokens=800)
    points = []
    for line in raw.splitlines():
        line = re.sub(r"^[\-\*\d\.\)\s]+", "", line).strip()
        if line:
            points.append(line)
    return points[:limit] or ([raw.strip()] if raw.strip() else [])


def generate_revision_notes(text: str, title: str = "Document") -> str:
    text = _clean(text)
    if not text:
        return "No text available for revision notes."
    return _llm(
        "You create concise exam revision notes.",
        f"Create revision notes for '{title}' with sections: Overview, Key Concepts, Definitions, Important Facts, Quick Revision Bullets.\n\nText:\n{text[:12000]}",
    )


def summary_to_pdf_bytes(title: str, content: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=0.7*inch, rightMargin=0.7*inch, topMargin=0.7*inch, bottomMargin=0.7*inch)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=8))
    story = [Paragraph(title.replace("<", "&lt;").replace(">", "&gt;"), styles["Title"]), Spacer(1, 0.2*inch)]
    for block in (content or "").split("\n"):
        block = block.strip()
        if not block:
            story.append(Spacer(1, 0.08*inch))
            continue
        safe = block.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        style = styles["Heading3"] if len(safe) < 80 and safe.endswith(":") else styles["BodySmall"]
        story.append(Paragraph(safe, style))
    doc.build(story)
    return buf.getvalue()
