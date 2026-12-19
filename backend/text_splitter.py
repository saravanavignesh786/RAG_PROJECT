"""Text chunking preserving page metadata."""

from __future__ import annotations

import re
from typing import Any

from config import Settings, get_settings


def _normalize(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split_long(text: str, chunk_size: int, overlap: int) -> list[str]:
    out: list[str] = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(text):
        end = min(len(text), start + chunk_size)
        chunk = text[start:end].strip()
        if chunk:
            out.append(chunk)
        if end >= len(text):
            break
        start += step
    return out


def split_text(text: str, settings: Settings | None = None) -> list[str]:
    settings = settings or get_settings()
    text = _normalize(text)
    if not text:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        if len(para) <= settings.chunk_size:
            units.append(para)
            continue
        buf = ""
        for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", para):
            sent = sent.strip()
            if not sent:
                continue
            if len(sent) > settings.chunk_size:
                if buf:
                    units.append(buf)
                    buf = ""
                units.extend(_split_long(sent, settings.chunk_size, settings.chunk_overlap))
                continue
            candidate = f"{buf} {sent}".strip() if buf else sent
            if len(candidate) <= settings.chunk_size:
                buf = candidate
            else:
                if buf:
                    units.append(buf)
                buf = sent
        if buf:
            units.append(buf)

    chunks: list[str] = []
    current = ""
    for unit in units:
        candidate = f"{current}\n\n{unit}".strip() if current else unit
        if len(candidate) <= settings.chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            if len(unit) > settings.chunk_size:
                chunks.extend(_split_long(unit, settings.chunk_size, settings.chunk_overlap))
                current = ""
            else:
                current = unit
    if current:
        chunks.append(current)
    return [c for c in chunks if c]


def chunk_document(document: dict[str, Any], settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    chunks: list[dict[str, Any]] = []
    idx = 0
    for page in document.get("pages", []):
        text = _normalize(page.get("text") or "")
        if not text:
            continue
        for piece in split_text(text, settings):
            chunks.append({
                "doc_id": document.get("doc_id"),
                "filename": document.get("filename") or "document.pdf",
                "page_number": int(page.get("page_number") or 0),
                "chunk_index": idx,
                "text": piece,
                "char_count": len(piece),
            })
            idx += 1
    return chunks
