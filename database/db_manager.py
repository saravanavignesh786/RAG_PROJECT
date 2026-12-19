"""SQLite persistence for documents, chats, quizzes, flashcards, analytics."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import DB_PATH


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class DatabaseManager:
    def __init__(self, db_path: Path | str = DB_PATH):
        self.db_path = Path(db_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    stored_name TEXT NOT NULL,
                    path TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL DEFAULT 0,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'pending',
                    error_message TEXT,
                    extracted_text_preview TEXT,
                    uploaded_at TEXT NOT NULL,
                    processed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sources_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS activity_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    activity_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS quiz_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER,
                    document_name TEXT,
                    difficulty TEXT NOT NULL,
                    total_questions INTEGER NOT NULL,
                    correct_answers INTEGER NOT NULL,
                    score REAL NOT NULL,
                    quiz_json TEXT NOT NULL,
                    answers_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE SET NULL
                );
                CREATE TABLE IF NOT EXISTS flashcard_sets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER,
                    document_name TEXT,
                    title TEXT NOT NULL,
                    cards_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE SET NULL
                );
                CREATE TABLE IF NOT EXISTS flashcard_progress (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    set_id INTEGER NOT NULL,
                    card_index INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(set_id) REFERENCES flashcard_sets(id) ON DELETE CASCADE,
                    UNIQUE(set_id, card_index)
                );
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def _rows(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def _row(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(query, params).fetchone()
        return dict(row) if row else None

    def _execute(self, query: str, params: tuple[Any, ...] = ()) -> int:
        with self._connect() as conn:
            cur = conn.execute(query, params)
            conn.commit()
            return int(cur.lastrowid)

    def add_document(self, filename: str, stored_name: str, path: str, size_bytes: int) -> int:
        doc_id = self._execute(
            "INSERT INTO documents(filename, stored_name, path, size_bytes, status, uploaded_at) VALUES (?,?,?,?,'pending',?)",
            (filename, stored_name, path, size_bytes, utc_now()),
        )
        self.log_activity("document", "Document uploaded", f"{filename} uploaded for processing.")
        return doc_id

    def update_document(self, doc_id: int, **kwargs: Any) -> None:
        fields: list[str] = []
        params: list[Any] = []
        mapping = {
            "status": "status", "page_count": "page_count", "chunk_count": "chunk_count",
            "error_message": "error_message", "extracted_text_preview": "extracted_text_preview",
        }
        for key, column in mapping.items():
            if key in kwargs and kwargs[key] is not None:
                fields.append(f"{column} = ?")
                value = kwargs[key]
                params.append(value[:1000] if key == "extracted_text_preview" else value)
        if kwargs.get("processed"):
            fields.append("processed_at = ?")
            params.append(utc_now())
        if not fields:
            return
        params.append(doc_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE documents SET {', '.join(fields)} WHERE id = ?", params)
            conn.commit()

    def list_documents(self, status: str | None = None) -> list[dict[str, Any]]:
        if status:
            return self._rows("SELECT * FROM documents WHERE status=? ORDER BY uploaded_at DESC", (status,))
        return self._rows("SELECT * FROM documents ORDER BY uploaded_at DESC")

    def get_document(self, doc_id: int) -> dict[str, Any] | None:
        return self._row("SELECT * FROM documents WHERE id=?", (doc_id,))

    def delete_document(self, doc_id: int) -> dict[str, Any] | None:
        doc = self.get_document(doc_id)
        if doc:
            with self._connect() as conn:
                conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
                conn.commit()
            self.log_activity("document", "Document deleted", f"{doc['filename']} was removed.")
        return doc

    def create_chat_session(self, title: str = "New study chat") -> int:
        now = utc_now()
        return self._execute("INSERT INTO chat_sessions(title,created_at,updated_at) VALUES (?,?,?)", (title[:80], now, now))

    def ensure_chat_session(self, session_id: int | None) -> int:
        if session_id and self._row("SELECT id FROM chat_sessions WHERE id=?", (session_id,)):
            return int(session_id)
        return self.create_chat_session()

    def touch_chat_session(self, session_id: int, title: str | None = None) -> None:
        if title:
            self._execute("UPDATE chat_sessions SET title=?, updated_at=? WHERE id=?", (title[:80], utc_now(), session_id))
        else:
            self._execute("UPDATE chat_sessions SET updated_at=? WHERE id=?", (utc_now(), session_id))

    def add_chat_message(self, session_id: int, role: str, content: str, sources: list[dict[str, Any]] | None = None) -> int:
        msg_id = self._execute(
            "INSERT INTO chat_messages(session_id,role,content,sources_json,created_at) VALUES (?,?,?,?,?)",
            (session_id, role, content, json.dumps(sources or [], ensure_ascii=False), utc_now()),
        )
        self.touch_chat_session(session_id)
        if role == "user":
            self.log_activity("chat", "Question asked", content[:120])
        return msg_id

    def get_chat_messages(self, session_id: int) -> list[dict[str, Any]]:
        rows = self._rows("SELECT * FROM chat_messages WHERE session_id=? ORDER BY id ASC", (session_id,))
        for row in rows:
            try:
                row["sources"] = json.loads(row.get("sources_json") or "[]")
            except json.JSONDecodeError:
                row["sources"] = []
        return rows

    def list_chat_sessions(self, query: str = "") -> list[dict[str, Any]]:
        if query:
            like = f"%{query.lower()}%"
            return self._rows(
                """SELECT s.*, (SELECT content FROM chat_messages m WHERE m.session_id=s.id ORDER BY m.id DESC LIMIT 1) AS last_message
                   FROM chat_sessions s WHERE LOWER(s.title) LIKE ? OR EXISTS
                   (SELECT 1 FROM chat_messages m WHERE m.session_id=s.id AND LOWER(m.content) LIKE ?)
                   ORDER BY s.updated_at DESC""",
                (like, like),
            )
        return self._rows(
            "SELECT s.*, (SELECT content FROM chat_messages m WHERE m.session_id=s.id ORDER BY m.id DESC LIMIT 1) AS last_message FROM chat_sessions s ORDER BY s.updated_at DESC"
        )

    def clear_chat_session(self, session_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chat_messages WHERE session_id=?", (session_id,))
            conn.commit()
        self.touch_chat_session(session_id)

    def delete_chat_session(self, session_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chat_sessions WHERE id=?", (session_id,))
            conn.commit()

    def log_activity(self, activity_type: str, title: str, details: str = "") -> None:
        self._execute("INSERT INTO activity_log(activity_type,title,details,created_at) VALUES (?,?,?,?)", (activity_type, title, details[:500], utc_now()))

    def recent_activity(self, limit: int = 8) -> list[dict[str, Any]]:
        return self._rows("SELECT * FROM activity_log ORDER BY id DESC LIMIT ?", (limit,))

    def get_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            docs = conn.execute("SELECT COUNT(*) c, COALESCE(SUM(size_bytes),0) s FROM documents WHERE status='ready'").fetchone()
            questions = conn.execute("SELECT COUNT(*) c FROM chat_messages WHERE role='user'").fetchone()
            quizzes = conn.execute("SELECT COUNT(*) c FROM quiz_results").fetchone()
            flashcards = conn.execute("SELECT COUNT(*) c FROM flashcard_sets").fetchone()
            avg = conn.execute("SELECT AVG(score) a FROM quiz_results").fetchone()
        return {
            "documents": int(docs["c"] or 0), "storage_bytes": int(docs["s"] or 0),
            "questions": int(questions["c"] or 0), "quizzes": int(quizzes["c"] or 0),
            "flashcard_sets": int(flashcards["c"] or 0), "avg_quiz_score": float(avg["a"] or 0.0),
        }

    def save_quiz_result(self, *, document_id: int | None, document_name: str | None, difficulty: str, total_questions: int, correct_answers: int, score: float, quiz: list[dict[str, Any]], answers: dict[str, Any]) -> int:
        result_id = self._execute(
            """INSERT INTO quiz_results(document_id,document_name,difficulty,total_questions,correct_answers,score,quiz_json,answers_json,created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (document_id, document_name, difficulty, total_questions, correct_answers, score,
             json.dumps(quiz, ensure_ascii=False), json.dumps(answers, ensure_ascii=False), utc_now()),
        )
        self.log_activity("quiz", "Quiz completed", f"{document_name or 'Study material'}: {correct_answers}/{total_questions} ({score:.0f}%).")
        return result_id

    def list_quiz_results(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self._rows("SELECT * FROM quiz_results ORDER BY id DESC LIMIT ?", (limit,))
        for row in rows:
            row["quiz"] = json.loads(row.get("quiz_json") or "[]")
            row["answers"] = json.loads(row.get("answers_json") or "{}")
        return rows

    def save_flashcard_set(self, *, document_id: int | None, document_name: str | None, title: str, cards: list[dict[str, Any]]) -> int:
        set_id = self._execute(
            "INSERT INTO flashcard_sets(document_id,document_name,title,cards_json,created_at) VALUES (?,?,?,?,?)",
            (document_id, document_name, title, json.dumps(cards, ensure_ascii=False), utc_now()),
        )
        self.log_activity("flashcards", "Flashcards created", f"{title} ({len(cards)} cards).")
        return set_id

    def list_flashcard_sets(self) -> list[dict[str, Any]]:
        rows = self._rows("SELECT * FROM flashcard_sets ORDER BY id DESC")
        for row in rows:
            row["cards"] = json.loads(row.get("cards_json") or "[]")
        return rows

    def get_flashcard_set(self, set_id: int) -> dict[str, Any] | None:
        row = self._row("SELECT * FROM flashcard_sets WHERE id=?", (set_id,))
        if not row:
            return None
        row["cards"] = json.loads(row.get("cards_json") or "[]")
        row["progress"] = self.get_flashcard_progress(set_id)
        return row

    def set_flashcard_status(self, set_id: int, card_index: int, status: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO flashcard_progress(set_id,card_index,status,updated_at) VALUES (?,?,?,?)
                   ON CONFLICT(set_id,card_index) DO UPDATE SET status=excluded.status, updated_at=excluded.updated_at""",
                (set_id, card_index, status, utc_now()),
            )
            conn.commit()

    def get_flashcard_progress(self, set_id: int) -> dict[int, str]:
        return {int(r["card_index"]): str(r["status"]) for r in self._rows("SELECT card_index,status FROM flashcard_progress WHERE set_id=?", (set_id,))}

    def save_setting(self, key: str, value: Any) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO app_settings(key,value,updated_at) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (key, json.dumps(value, ensure_ascii=False), utc_now()),
            )
            conn.commit()

    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self._row("SELECT value FROM app_settings WHERE key=?", (key,))
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return default

    def all_settings(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for row in self._rows("SELECT key,value FROM app_settings"):
            try:
                out[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                out[row["key"]] = row["value"]
        return out
