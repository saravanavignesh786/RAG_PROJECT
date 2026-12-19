"""Quiz generation and grading."""

from __future__ import annotations

import re
from typing import Any

from backend.llm import chat_completion, extract_json_object


def generate_quiz(text: str, *, difficulty: str = "Medium", count: int = 5, question_types: list[str] | None = None) -> list[dict[str, Any]]:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        return []
    types = question_types or ["mcq", "true_false", "short_answer"]
    system = "You create high-quality exam questions from study material. Return valid JSON only."
    user = (
        f"Create {count} {difficulty.lower()} questions. Allowed types: {', '.join(types)}.\n"
        "Return JSON array; each item: type, difficulty, question, options (array), answer, explanation.\n"
        "For true_false use options [\"True\",\"False\"]. For mcq provide exactly 4 options and answer matching one option.\n"
        "Stay grounded in the material.\n\nMaterial:\n" + text[:12000]
    )
    try:
        raw = chat_completion([{"role": "system", "content": system}, {"role": "user", "content": user}], temperature=0.3, max_tokens=1800)
        parsed = extract_json_object(raw)
        if isinstance(parsed, dict) and "questions" in parsed:
            parsed = parsed["questions"]
        if isinstance(parsed, list):
            cleaned = []
            for item in parsed:
                if not isinstance(item, dict):
                    continue
                qtype = str(item.get("type", "mcq")).lower()
                qtype = qtype if qtype in {"mcq", "true_false", "short_answer"} else "mcq"
                options = item.get("options") or []
                if qtype == "true_false":
                    options = ["True", "False"]
                elif qtype == "mcq":
                    options = [str(o) for o in options][:4]
                    while len(options) < 4:
                        options.append(f"Option {len(options)+1}")
                else:
                    options = []
                q = str(item.get("question", "")).strip()
                if q:
                    cleaned.append({
                        "type": qtype, "difficulty": difficulty, "question": q,
                        "options": options, "answer": item.get("answer", ""),
                        "explanation": str(item.get("explanation", "")).strip() or "Based on the uploaded material.",
                    })
            if cleaned:
                return cleaned[:count]
    except Exception:
        pass
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 50]
    return [{
        "type": "mcq", "difficulty": difficulty,
        "question": f"Which statement is supported by: '{s[:120]}...'?",
        "options": [s[:80], "An unrelated claim", "A contradictory claim", "None of the above"],
        "answer": s[:80], "explanation": "This is based on the uploaded study material.",
    } for s in sentences[:count]]


def grade_quiz(quiz: list[dict[str, Any]], answers: dict[str, Any]) -> dict[str, Any]:
    correct, details = 0, []
    for i, q in enumerate(quiz):
        user_answer, expected = answers.get(str(i), ""), q.get("answer", "")
        if q.get("type") in {"mcq", "true_false"}:
            ok = str(user_answer).strip().lower() == str(expected).strip().lower()
        else:
            ua = {t for t in re.sub(r"[^a-z0-9 ]", " ", str(user_answer).lower()).split() if len(t) > 2}
            ex = {t for t in re.sub(r"[^a-z0-9 ]", " ", str(expected).lower()).split() if len(t) > 2}
            ok = len(ua & ex) >= max(1, min(3, len(ex))) if ex else False
        correct += int(ok)
        details.append({
            "index": i, "question": q.get("question"), "user_answer": user_answer,
            "correct_answer": expected, "is_correct": ok, "explanation": q.get("explanation", ""),
        })
    total = len(quiz)
    score = round(correct / total * 100, 2) if total else 0.0
    return {"total": total, "correct": correct, "score": score, "details": details}
