"""FAISS vector store with local metadata."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from config import VECTOR_DIR


class VectorStoreError(RuntimeError):
    pass


class FAISSVectorStore:
    def __init__(self, directory: Path | str = VECTOR_DIR, index_name: str = "index"):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.index_path = self.directory / f"{index_name}.faiss"
        self.meta_path = self.directory / f"{index_name}.json"
        self.index = None
        self.records: list[dict[str, Any]] = []
        self.dimension: int | None = None
        self._load()

    @property
    def size(self) -> int:
        return len(self.records)

    def _load(self) -> None:
        if self.meta_path.exists():
            try:
                payload = json.loads(self.meta_path.read_text(encoding="utf-8"))
                self.records = payload.get("records", [])
                self.dimension = payload.get("dimension")
            except Exception:
                self.records, self.dimension = [], None
        if self.index_path.exists():
            try:
                import faiss
                self.index = faiss.read_index(str(self.index_path))
                if self.index is not None:
                    self.dimension = int(self.index.d)
            except Exception:
                self.index = None

    def save(self) -> None:
        self.meta_path.write_text(json.dumps({"dimension": self.dimension, "records": self.records}, ensure_ascii=False), encoding="utf-8")
        if self.index is not None:
            try:
                import faiss
                faiss.write_index(self.index, str(self.index_path))
            except Exception as exc:
                raise VectorStoreError(f"Could not save FAISS index: {exc}") from exc

    def reset(self) -> None:
        self.index, self.records, self.dimension = None, [], None
        for path in (self.index_path, self.meta_path, self.directory / "vectors.npy"):
            if path.exists():
                path.unlink()

    def _ensure_index(self, dim: int) -> None:
        if self.index is not None:
            return
        try:
            import faiss
        except Exception as exc:
            raise VectorStoreError("faiss-cpu required") from exc
        self.dimension = dim
        self.index = faiss.IndexFlatIP(dim)

    def add(self, vectors: np.ndarray, metadatas: list[dict[str, Any]]) -> None:
        vectors = np.asarray(vectors, dtype="float32")
        if vectors.ndim != 2 or len(vectors) != len(metadatas) or not len(vectors):
            return
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1
        vectors = vectors / norms
        self._ensure_index(int(vectors.shape[1]))
        if self.dimension != vectors.shape[1]:
            raise VectorStoreError("Embedding dimension mismatch. Delete data/vector_db and reprocess documents.")
        self.index.add(vectors)
        self.records.extend(metadatas)
        self.save()

    def add_with_persisted_vectors(self, vectors: np.ndarray, metadatas: list[dict[str, Any]]) -> None:
        vectors = np.asarray(vectors, dtype="float32")
        vec_path = self.directory / "vectors.npy"
        if vec_path.exists():
            old = np.load(vec_path)
            vectors_all = np.vstack([old, vectors]) if old.size and old.shape[1] == vectors.shape[1] else vectors
        else:
            vectors_all = vectors
        np.save(vec_path, vectors_all)
        self.add(vectors, metadatas)

    def remove_document(self, doc_id: int) -> int:
        keep = [i for i, r in enumerate(self.records) if int(r.get("doc_id", -1)) != int(doc_id)]
        removed = len(self.records) - len(keep)
        if removed <= 0:
            return 0
        vec_path = self.directory / "vectors.npy"
        if vec_path.exists():
            vectors = np.load(vec_path)
            if len(vectors) == len(self.records):
                vectors = vectors[keep]
                if len(vectors):
                    np.save(vec_path, vectors)
                    self.records = [self.records[i] for i in keep]
                    self._rebuild(vectors)
                    self.save()
                    return removed
        self.reset()
        self.save()
        return removed

    def _rebuild(self, vectors: np.ndarray) -> None:
        import faiss
        vectors = np.asarray(vectors, dtype="float32")
        if not vectors.size:
            self.reset()
            return
        self.dimension = int(vectors.shape[1])
        self.index = faiss.IndexFlatIP(self.dimension)
        self.index.add(vectors)

    def search(self, query_vector: np.ndarray, *, top_k: int = 6, doc_ids: list[int] | None = None, threshold: float = 0.0) -> list[dict[str, Any]]:
        if self.index is None or not self.size:
            return []
        q = np.asarray(query_vector, dtype="float32")
        if q.ndim == 1:
            q = q.reshape(1, -1)
        norms = np.linalg.norm(q, axis=1, keepdims=True)
        norms[norms == 0] = 1
        q = q / norms
        search_k = min(self.size, max(top_k * 5, top_k) if doc_ids else top_k)
        scores, indices = self.index.search(q, search_k)
        allowed = set(int(d) for d in doc_ids) if doc_ids else None
        out: list[dict[str, Any]] = []
        for score, idx in zip(scores[0].tolist(), indices[0].tolist()):
            if idx < 0 or idx >= len(self.records):
                continue
            record = dict(self.records[idx])
            if allowed is not None and int(record.get("doc_id", -1)) not in allowed:
                continue
            record["score"] = float(score)
            if record["score"] < threshold:
                continue
            out.append(record)
            if len(out) >= top_k:
                break
        return out
