"""Application service wiring DB, PDFs, embeddings, FAISS, RAG."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

from backend.chatbot import Chatbot
from backend.embeddings import embed_texts, embedding_info
from backend.flashcard_generator import generate_flashcards
from backend.llm import chat_completion
from backend.pdf_loader import PDFLoadError, extract_preview, load_pdf, validate_pdf_upload
from backend.quiz_generator import generate_quiz, grade_quiz
from backend.rag_pipeline import RAGPipeline
from backend.retriever import Retriever
from backend.summarizer import detect_chapters, extract_important_points, generate_revision_notes, summarize_text
from backend.text_splitter import chunk_document
from backend.vector_store import FAISSVectorStore
from config import Settings, UPLOAD_DIR, get_settings
from database.db_manager import DatabaseManager


class StudyService:
    def __init__(self, settings: Settings | None = None, db: DatabaseManager | None = None):
        self.settings = settings or get_settings()
        self.db = db or DatabaseManager()
        self.vector_store = FAISSVectorStore()
        self.retriever = Retriever(self.vector_store, settings=self.settings)
        self.rag = RAGPipeline(self.retriever, settings=self.settings)
        self.chatbot = Chatbot(self.rag)

    def refresh(self, settings: Settings | None = None) -> None:
        if settings is not None:
            self.settings = settings
        self.retriever.settings = self.settings
        self.rag.settings = self.settings

    # Documents
    def ingest_upload(self, filename: str, file_bytes: bytes) -> dict[str, Any]:
        validate_pdf_upload(filename, len(file_bytes), self.settings)
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).name).strip("._") or "document.pdf"
        if not safe.lower().endswith(".pdf"):
            safe += ".pdf"
        stored = f"{uuid.uuid4().hex[:12]}_{safe}"
        dest = UPLOAD_DIR / stored
        dest.write_bytes(file_bytes)
        doc_id = self.db.add_document(filename=safe, stored_name=stored, path=str(dest), size_bytes=len(file_bytes))
        try:
            return {"ok": True, "doc_id": doc_id, **self.index_document(doc_id)}
        except Exception as exc:
            self.db.update_document(doc_id, status="error", error_message=str(exc), processed=True)
            return {"ok": False, "doc_id": doc_id, "error": str(exc)}

    def index_document(self, doc_id: int) -> dict[str, Any]:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise PDFLoadError("Document record not found.")
        self.db.update_document(doc_id, status="processing", error_message="")
        loaded = load_pdf(doc["path"], settings=self.settings)
        loaded["doc_id"], loaded["filename"] = doc_id, doc["filename"]
        if not loaded.get("full_text"):
            raise PDFLoadError("No extractable text found. Enable OCR in Settings for scanned PDFs.")
        chunks = chunk_document(loaded, settings=self.settings)
        if not chunks:
            raise PDFLoadError("Document could not be chunked.")
        vectors = embed_texts([c["text"] for c in chunks], settings=self.settings)
        self.vector_store.remove_document(doc_id)
        self.vector_store.add_with_persisted_vectors(vectors, chunks)
        self.db.update_document(
            doc_id, status="ready", page_count=loaded["page_count"], chunk_count=len(chunks),
            extracted_text_preview=extract_preview(loaded), error_message="", processed=True,
        )
        self.db.log_activity("document", "Document processed", f"{doc['filename']} indexed with {len(chunks)} chunks.")
        return {"filename": doc["filename"], "page_count": loaded["page_count"], "chunk_count": len(chunks)}

    def delete_document(self, doc_id: int) -> bool:
        doc = self.db.delete_document(doc_id)
        if not doc:
            return False
        self.vector_store.remove_document(doc_id)
        path = Path(doc.get("path", ""))
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass
        return True

    def get_document_text(self, doc_id: int) -> dict[str, Any]:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise PDFLoadError("Document not found.")
        loaded = load_pdf(doc["path"], settings=self.settings)
        loaded["doc_id"], loaded["filename"] = doc_id, doc["filename"]
        return loaded

    def get_combined_context(self, doc_ids: list[int] | None = None, max_chars: int = 12000) -> str:
        docs = self.db.list_documents(status="ready")
        if doc_ids:
            wanted = set(int(i) for i in doc_ids)
            docs = [d for d in docs if int(d["id"]) in wanted]
        parts, total = [], 0
        for doc in docs:
            try:
                text = self.get_document_text(int(doc["id"])).get("full_text", "")
            except Exception:
                continue
            snippet = text[:max(0, max_chars - total)]
            if snippet:
                parts.append(f"## {doc['filename']}\n{snippet}")
                total += len(snippet)
            if total >= max_chars:
                break
        return "\n\n".join(parts)

    # Chat
    def ask(self, question: str, *, doc_ids: list[int] | None = None, history: list[dict[str, str]] | None = None, stream: bool = True) -> dict[str, Any]:
        return self.chatbot.ask(question, doc_ids=doc_ids, history=history, stream=stream)

    def suggested_questions(self, doc_ids: list[int] | None = None) -> list[str]:
        return self.chatbot.suggest_questions(self.get_combined_context(doc_ids, max_chars=6000))

    def follow_up_questions(self, question: str, answer: str) -> list[str]:
        return self.chatbot.follow_up_questions(question, answer)

    # Study tools
    def summarize_document(self, doc_id: int, mode: str = "detailed") -> dict[str, Any]:
        loaded = self.get_document_text(doc_id)
        result = {
            "summary": summarize_text(loaded["full_text"], mode=mode, title=loaded["filename"]),
            "key_points": extract_important_points(loaded["full_text"]),
            "chapters": detect_chapters(loaded.get("pages", [])),
            "revision_notes": generate_revision_notes(loaded["full_text"], title=loaded["filename"]),
            "document": loaded,
        }
        self.db.log_activity("summary", "Summary generated", f"{loaded['filename']} ({mode}).")
        return result

    def summarize_chapter(self, doc_id: int, chapter_title: str, start: int, end: int, mode: str = "detailed") -> str:
        loaded = self.get_document_text(doc_id)
        text = "\n\n".join(p.get("text", "") for p in loaded.get("pages", []) if start <= int(p.get("page_number", 0)) <= end)
        return summarize_text(text, mode=mode, title=f"{loaded['filename']} - {chapter_title}")

    def generate_quiz_for_docs(self, doc_ids: list[int], difficulty: str, count: int, types: list[str]) -> list[dict[str, Any]]:
        return generate_quiz(self.get_combined_context(doc_ids, max_chars=12000), difficulty=difficulty, count=count, question_types=types)

    def grade_quiz(self, quiz: list[dict[str, Any]], answers: dict[str, Any]) -> dict[str, Any]:
        return grade_quiz(quiz, answers)

    def generate_flashcards_for_docs(self, doc_ids: list[int], count: int = 10) -> list[dict[str, Any]]:
        docs = self.db.list_documents(status="ready")
        selected = [d for d in docs if int(d["id"]) in set(doc_ids)] if doc_ids else docs
        title = selected[0]["filename"] if len(selected) == 1 else "Multiple Documents"
        return generate_flashcards(self.get_combined_context(doc_ids, max_chars=12000), count=count, title=title)

    def explain_concept(self, concept: str, doc_ids: list[int] | None = None, level: str = "simple") -> dict[str, Any]:
        results = self.retriever.retrieve(concept, doc_ids=doc_ids, top_k=5)
        context = self.retriever.format_context(results)
        prompt = (
            f"Explain '{concept}' in {level} English for a student. Use the context as primary source. "
            "Include simple explanation, key terms, example, and step-by-step breakdown. Cite as [filename, page X].\n\n"
            f"Context:\n{context or 'No relevant context found.'}"
        )
        try:
            answer = chat_completion(
                [{"role": "system", "content": "You are a patient tutor."}, {"role": "user", "content": prompt}],
                settings=self.settings, temperature=0.3, max_tokens=1400,
            )
        except Exception as exc:
            answer = f"Could not generate explanation: {exc}"
        return {"answer": answer, "sources": self.retriever.sources(results)}

    def exam_important_questions(self, doc_ids: list[int], count: int = 8) -> str:
        context = self.get_combined_context(doc_ids, max_chars=12000)
        try:
            return chat_completion(
                [{"role": "system", "content": "You create exam-oriented study materials."},
                 {"role": "user", "content": f"Generate {count} important exam questions with brief answer guidance.\n\nMaterial:\n{context}"}],
                settings=self.settings, temperature=0.3, max_tokens=1600,
            )
        except Exception as exc:
            return f"Could not generate questions: {exc}"

    def mock_test(self, doc_ids: list[int], difficulty: str = "Medium", count: int = 10) -> list[dict[str, Any]]:
        return self.generate_quiz_for_docs(doc_ids, difficulty, count, ["mcq", "true_false", "short_answer"])

    def compare_documents(self, doc_a: int, doc_b: int) -> str:
        a, b = self.get_document_text(doc_a), self.get_document_text(doc_b)
        prompt = (
            f"Compare these documents. Provide similarities, differences, overlap, unique topics, and what to study first.\n\n"
            f"A: {a['filename']}\n{a['full_text'][:6000]}\n\nB: {b['filename']}\n{b['full_text'][:6000]}"
        )
        try:
            return chat_completion(
                [{"role": "system", "content": "You compare academic documents clearly."}, {"role": "user", "content": prompt}],
                settings=self.settings, temperature=0.2, max_tokens=1400,
            )
        except Exception as exc:
            return f"Could not compare documents: {exc}"

    def embedding_status(self) -> dict[str, Any]:
        return embedding_info(self.settings)
