"""RAG orchestration with strict source grounding."""

from __future__ import annotations

from typing import Any, Generator

from backend.llm import LLMError, chat_completion, ensure_messages, stream_chat_completion
from backend.retriever import Retriever
from config import Settings, get_settings

NOT_FOUND_MESSAGE = (
    "I couldn't find that information in the uploaded documents. "
    "Please upload the relevant PDF or ask a question covered by your study materials."
)

SYSTEM_PROMPT = """You are RAG Study Assistant, a careful academic tutor.
Rules:
- Answer using ONLY the provided document context.
- If the context does not contain the answer, say clearly that the information was not found in the uploaded documents.
- Never fabricate facts, citations, or page numbers.
- Cite sources inline as [filename, page X] when supported by context.
- Be clear, structured, and helpful for exam preparation.
- If the user asks for explanation beyond context, distinguish clearly between context-grounded facts and general explanation."""


class RAGPipeline:
    def __init__(self, retriever: Retriever, settings: Settings | None = None):
        self.retriever = retriever
        self.settings = settings or get_settings()

    def retrieve(self, question: str, doc_ids: list[int] | None = None) -> list[dict[str, Any]]:
        return self.retriever.retrieve(question, doc_ids=doc_ids)

    def _user_prompt(self, question: str, results: list[dict[str, Any]]) -> str:
        context = self.retriever.format_context(results)
        return (
            "Use the retrieved study material to answer the student's question.\n\n"
            f"Retrieved context:\n{context}\n\nStudent question: {question}\n\n"
            "Requirements: ground every key claim in context; cite as [filename, page X]; "
            "if context is insufficient, use the not-found message."
        )

    def answer(self, question: str, *, doc_ids: list[int] | None = None, history: list[dict[str, str]] | None = None) -> dict[str, Any]:
        results = self.retrieve(question, doc_ids=doc_ids)
        if not results:
            return {"answer": NOT_FOUND_MESSAGE, "sources": [], "retrieved": []}
        messages = ensure_messages(SYSTEM_PROMPT, self._user_prompt(question, results), history)
        try:
            answer = chat_completion(messages, settings=self.settings)
        except LLMError as exc:
            return {"answer": f"I could not generate a response because the LLM request failed: {exc}", "sources": self.retriever.sources(results), "retrieved": results, "error": str(exc)}
        return {"answer": answer or NOT_FOUND_MESSAGE, "sources": self.retriever.sources(results), "retrieved": results}

    def stream_answer(self, question: str, *, doc_ids: list[int] | None = None, history: list[dict[str, str]] | None = None):
        results = self.retrieve(question, doc_ids=doc_ids)
        if not results:
            def one() -> Generator[str, None, None]:
                yield NOT_FOUND_MESSAGE
            return results, one(), None
        messages = ensure_messages(SYSTEM_PROMPT, self._user_prompt(question, results), history)
        try:
            return results, stream_chat_completion(messages, settings=self.settings), None
        except LLMError as exc:
            return results, None, str(exc)
