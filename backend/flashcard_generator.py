"""Flashcard generation."""

from __future__ import annotations

import re
from typing import Any

from backend.llm import chat_completion, extract_json_object


def generate_flashcards(text: str, *, count: int = 10, title: str = "Study Flashcards") -> list[dict[str, Any]]:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        return []
    system = "You create effective study flashcards. Return valid JSON only."
    user = f"Create {count} flashcards. Return JSON array with question, answer, tag. Stay grounded.\n\nMaterial:\n{text[:12000]}"
    try:
        raw = chat_completion([{"role": "system", "content": system}, {"role": "user", "content": user}], temperature=0.3, max_tokens=1600)
        parsed = extract_json_object(raw)
        if isinstance(parsed, dict) and "flashcards" in parsed:
            parsed = parsed["flashcards"]
        if isinstance(parsed, list):
            cards = []
            for item in parsed:
                if not isinstance(item, dict):
                    continue
                q, a = str(item.get("question", "")).strip(), str(item.get("answer", "")).strip()
                if q and a:
                    cards.append({"question": q, "answer": a, "tag": str(item.get("tag", "General")).strip() or "General"})
            if cards:
                return cards[:count]
    except Exception:
        pass
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 40]
    return [{"question": f"What does the material say about {' '.join(s.split()[:6])}?", "answer": s, "tag": title[:24]} for s in sentences[:count]]
