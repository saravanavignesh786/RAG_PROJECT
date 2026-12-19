"""Semantic retrieval."""

from __future__ import annotations

from typing import Any

from backend.embeddings import embed_texts
from backend.vector_store import FAISSVectorStore
from config import Settings, get_settings


class Retriever:
    def __init__(self, store: FAISSVectorStore, settings: Settings | None = None):
        self.store = store
        self.settings = settings or get_settings()

    def retrieve(self, query: str, *, top_k: int | None = None, doc_ids: list[int] | None = None, threshold: float | None = None) -> list[dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        k = top_k or self.settings.top_k
        thresh = self.settings.similarity_threshold if threshold is None else threshold
        vector = embed_texts([query], settings=self.settings)
        return self.store.search(vector, top_k=k, doc_ids=doc_ids, threshold=thresh)

    @staticmethod
    def format_context(results: list[dict[str, Any]]) -> str:
        return "\n\n".join(
            f"[Source {i}] File: {r.get('filename','Unknown')} | Page: {r.get('page_number','?')} | Score: {float(r.get('score',0)):.3f}\n{(r.get('text') or '').strip()}"
            for i, r in enumerate(results, start=1)
        )

    @staticmethod
    def sources(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen, out = set(), []
        for r in results:
            key = (r.get("doc_id"), r.get("page_number"), r.get("chunk_index"))
            if key in seen:
                continue
            seen.add(key)
            excerpt = (r.get("text") or "").strip().replace("\n", " ")
            out.append({
                "doc_id": r.get("doc_id"), "filename": r.get("filename"),
                "page_number": r.get("page_number"), "chunk_index": r.get("chunk_index"),
                "score": round(float(r.get("score", 0)), 4),
                "excerpt": excerpt[:320] + ("..." if len(excerpt) > 320 else ""),
            })
        return out
