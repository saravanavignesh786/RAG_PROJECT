"""Chatbot service built on the RAG pipeline."""

from __future__ import annotations

from typing import Any

from backend.llm import chat_completion, extract_json_object
from backend.rag_pipeline import NOT_FOUND_MESSAGE, RAGPipeline


class Chatbot:
    def __init__(self, rag: RAGPipeline):
        self.rag = rag

    def ask(self, question: str, *, doc_ids: list[int] | None = None, history: list[dict[str, str]] | None = None, stream: bool = False) -> dict[str, Any]:
        if stream:
            results, gen, err = self.rag.stream_answer(question, doc_ids=doc_ids, history=history)
            if err:
                return {"answer": f"LLM error: {err}", "sources": self.rag.retriever.sources(results), "retrieved": results, "stream": None, "error": err}
            return {"answer": None, "sources": self.rag.retriever.sources(results), "retrieved": results, "stream": gen}
        return self.rag.answer(question, doc_ids=doc_ids, history=history)

    def suggest_questions(self, context: str, n: int = 4) -> list[str]:
        fallback = [
            "What are the main topics covered in my documents?",
            "Summarize the most important concepts from the uploaded PDFs.",
            "Create practice questions from this material.",
            "Explain the hardest concept in simple terms.",
        ]
        if not context.strip():
            return fallback
        prompt = f"Generate {n} concise study questions from this material. Return JSON: {{\"questions\": [\"...\"]}}.\n\n{context[:4000]}"
        try:
            raw = chat_completion(
                [{"role": "system", "content": "Generate study questions. Return JSON only."}, {"role": "user", "content": prompt}],
                settings=self.rag.settings, temperature=0.4, max_tokens=400,
            )
            parsed = extract_json_object(raw)
            if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
                qs = [str(q).strip() for q in parsed["questions"] if str(q).strip()]
                return qs[:n] if qs else fallback
        except Exception:
            return fallback
        return fallback

    def follow_up_questions(self, question: str, answer: str, n: int = 3) -> list[str]:
        if not answer or answer == NOT_FOUND_MESSAGE:
            return []
        prompt = (
            f"Suggest {n} short follow-up study questions. Return JSON: {{\"questions\": [\"...\"]}}.\n\n"
            f"Question: {question}\nAnswer: {answer[:2000]}"
        )
        try:
            raw = chat_completion(
                [{"role": "system", "content": "Suggest follow-up study questions. Return JSON only."}, {"role": "user", "content": prompt}],
                settings=self.rag.settings, temperature=0.4, max_tokens=300,
            )
            parsed = extract_json_object(raw)
            if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
                return [str(q).strip() for q in parsed["questions"] if str(q).strip()][:n]
        except Exception:
            return []
        return []
