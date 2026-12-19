"""Embedding backends."""

from __future__ import annotations

import hashlib
import os
from typing import Any

import numpy as np

os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
os.environ.setdefault("USE_TF", "0")

from config import Settings, get_settings


class EmbeddingError(RuntimeError):
    pass


class EmbeddingModel:
    def embed(self, texts: list[str]) -> np.ndarray:
        raise NotImplementedError

    @property
    def dimension(self) -> int:
        raise NotImplementedError


class HashEmbeddingModel(EmbeddingModel):
    def __init__(self, dim: int = 384):
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self._dim), dtype="float32")
        for i, text in enumerate(texts):
            tokens = [t.lower() for t in str(text).split() if t]
            for token in tokens:
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "little") % self._dim
                vectors[i, idx] += 1.0 if digest[4] % 2 == 0 else -1.0
            norm = np.linalg.norm(vectors[i])
            if norm:
                vectors[i] /= norm
        return vectors


class SentenceTransformerEmbeddingModel(EmbeddingModel):
    def __init__(self, model_name: str):
        try:
            from sentence_transformers import SentenceTransformer
        except Exception as exc:
            raise EmbeddingError("sentence-transformers unavailable") from exc
        self._model = SentenceTransformer(model_name)
        self._dim = int(self._model.get_sentence_embedding_dimension())

    @property
    def dimension(self) -> int:
        return self._dim

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self._dim), dtype="float32")
        return np.asarray(
            self._model.encode(texts, batch_size=32, show_progress_bar=False, convert_to_numpy=True, normalize_embeddings=True),
            dtype="float32",
        )


class OpenAIEmbeddingModel(EmbeddingModel):
    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise EmbeddingError("OPENAI_API_KEY required for OpenAI embeddings")
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self._dim = 1536 if "small" in model else 3072

    @property
    def dimension(self) -> int:
        return self._dim

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self._dim), dtype="float32")
        resp = self.client.embeddings.create(model=self.model, input=texts)
        data = sorted(resp.data, key=lambda x: x.index)
        vectors = np.array([d.embedding for d in data], dtype="float32")
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1
        vectors /= norms
        self._dim = vectors.shape[1]
        return vectors


_CACHE: dict[str, EmbeddingModel] = {}


def get_embedding_model(settings: Settings | None = None) -> EmbeddingModel:
    settings = settings or get_settings()
    backend = settings.embedding_backend
    key = f"{backend}:{settings.sentence_transformer_model}:{settings.openai_embedding_model}:{bool(settings.openai_api_key)}"
    if key in _CACHE:
        return _CACHE[key]
    if backend == "openai":
        model: EmbeddingModel = OpenAIEmbeddingModel(settings.openai_api_key, settings.openai_embedding_model)
    elif backend == "hash":
        model = HashEmbeddingModel()
    else:
        try:
            model = SentenceTransformerEmbeddingModel(settings.sentence_transformer_model)
        except Exception:
            model = HashEmbeddingModel()
    _CACHE[key] = model
    return model


def embed_texts(texts: list[str], settings: Settings | None = None) -> np.ndarray:
    return get_embedding_model(settings).embed(texts)


def embedding_info(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    model = get_embedding_model(settings)
    return {
        "backend": settings.embedding_backend,
        "model": settings.openai_embedding_model if settings.embedding_backend == "openai" else settings.sentence_transformer_model,
        "dimension": model.dimension,
    }
