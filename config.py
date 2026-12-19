"""Configuration and environment management for RAG Study Assistant."""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
VECTOR_DIR = DATA_DIR / "vector_db"
DB_PATH = DATA_DIR / "study_assistant.db"
FRONTEND_DIR = ROOT_DIR / "frontend"
ASSETS_DIR = ROOT_DIR / "assets"
ENV_PATH = ROOT_DIR / ".env"
ENV_EXAMPLE_PATH = ROOT_DIR / ".env.example"
LOGO_PATH = ASSETS_DIR / "logo.png"

for _directory in (DATA_DIR, UPLOAD_DIR, VECTOR_DIR, ASSETS_DIR):
    _directory.mkdir(parents=True, exist_ok=True)

load_dotenv(ENV_PATH, override=False)
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def _env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    return value.strip() if value is not None else default


def _env_int(name: str, default: int, minimum: int = 1, maximum: int | None = None) -> int:
    try:
        value = int(float(_env(name, str(default))))
    except (TypeError, ValueError):
        value = default
    value = max(minimum, value)
    return min(maximum, value) if maximum is not None else value


def _env_float(name: str, default: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    try:
        value = float(_env(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return min(maximum, max(minimum, value))


def _env_bool(name: str, default: bool = False) -> bool:
    return _env(name, "true" if default else "false").lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    llm_provider: str
    groq_api_key: str
    groq_model: str
    openai_api_key: str
    openai_model: str
    custom_base_url: str
    custom_model: str
    embedding_provider: str
    sentence_transformer_model: str
    openai_embedding_model: str
    chunk_size: int
    chunk_overlap: int
    top_k: int
    similarity_threshold: float
    temperature: float
    max_tokens: int
    max_file_size_mb: int
    ocr_enabled: bool
    ocr_language: str
    theme: str
    _resolved_provider: str = field(default="none", repr=False)
    _base_url: str = field(default="", repr=False)
    _model: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        self.llm_provider = self.llm_provider.lower().strip()
        self.embedding_provider = self.embedding_provider.lower().strip()
        self.theme = self.theme.lower().strip()
        if self.theme not in {"light", "dark"}:
            self.theme = "light"
        if self.chunk_overlap >= self.chunk_size:
            self.chunk_overlap = max(0, self.chunk_size // 5)
        self._resolve_llm()

    def _resolve_llm(self) -> None:
        provider = self.llm_provider
        if provider == "auto":
            provider = "groq" if self.groq_api_key else ("openai" if self.openai_api_key else "none")
        self._base_url = ""
        self._model = ""
        if provider == "groq":
            if not self.groq_api_key:
                provider = "none"
            else:
                self._base_url = "https://api.groq.com/openai/v1"
                self._model = self.groq_model or "openai/gpt-oss-20b"
        elif provider == "openai":
            if not self.openai_api_key:
                provider = "none"
            else:
                self._model = self.openai_model or "gpt-4o-mini"
        elif provider == "custom":
            if not self.custom_base_url:
                provider = "none"
            else:
                self._base_url = self.custom_base_url
                self._model = self.custom_model or "openai/gpt-oss-20b"
        else:
            provider = "none"
        self._resolved_provider = provider

    @property
    def provider(self) -> str:
        return self._resolved_provider

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def model(self) -> str:
        return self._model

    @property
    def api_key(self) -> str:
        if self.provider == "groq":
            return self.groq_api_key
        if self.provider == "openai":
            return self.openai_api_key
        if self.provider == "custom":
            return self.groq_api_key or self.openai_api_key
        return ""

    @property
    def is_configured(self) -> bool:
        return self.provider != "none" and bool(self.api_key or self.provider == "custom")

    @property
    def embedding_backend(self) -> str:
        if self.embedding_provider == "auto":
            return "openai" if self.openai_api_key else "sentence_transformers"
        return self.embedding_provider

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    def masked_dict(self) -> dict[str, Any]:
        def mask(value: str) -> str:
            if not value:
                return "Not configured"
            return f"{value[:4]}••••••••{value[-4:]}" if len(value) > 10 else "••••••••"

        return {
            "LLM provider": self.provider,
            "LLM model": self.model or "—",
            "Groq API key": mask(self.groq_api_key),
            "OpenAI API key": mask(self.openai_api_key),
            "Embedding backend": self.embedding_backend,
            "Chunk size": self.chunk_size,
            "Top-K": self.top_k,
            "Similarity threshold": self.similarity_threshold,
            "Max tokens": self.max_tokens,
            "OCR": "Enabled" if self.ocr_enabled else "Disabled",
            "Theme": self.theme.title(),
        }

    def runtime_overrides(self, overrides: dict[str, Any]) -> None:
        mapping = {
            "chunk_size": ("chunk_size", int),
            "chunk_overlap": ("chunk_overlap", int),
            "top_k": ("top_k", int),
            "similarity_threshold": ("similarity_threshold", float),
            "temperature": ("temperature", float),
            "max_tokens": ("max_tokens", int),
            "max_file_size_mb": ("max_file_size_mb", int),
            "ocr_enabled": ("ocr_enabled", bool),
            "ocr_language": ("ocr_language", str),
            "theme": ("theme", str),
            "llm_provider": ("llm_provider", str),
            "groq_model": ("groq_model", str),
            "openai_model": ("openai_model", str),
            "embedding_provider": ("embedding_provider", str),
        }
        for key, (attr, caster) in mapping.items():
            if key in overrides and overrides[key] is not None:
                try:
                    setattr(self, attr, caster(overrides[key]))
                except (TypeError, ValueError):
                    continue
        self._resolve_llm()


def load_settings() -> Settings:
    return Settings(
        llm_provider=_env("LLM_PROVIDER", "auto"),
        groq_api_key=_env("GROQ_API_KEY"),
        groq_model=_env("GROQ_MODEL", "openai/gpt-oss-20b"),
        openai_api_key=_env("OPENAI_API_KEY"),
        openai_model=_env("OPENAI_MODEL", "gpt-4o-mini"),
        custom_base_url=_env("CUSTOM_LLM_BASE_URL"),
        custom_model=_env("CUSTOM_LLM_MODEL"),
        embedding_provider=_env("EMBEDDING_PROVIDER", "sentence_transformers"),
        sentence_transformer_model=_env("SENTENCE_TRANSFORMER_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
        openai_embedding_model=_env("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
        chunk_size=_env_int("CHUNK_SIZE", 900, 200, 4000),
        chunk_overlap=_env_int("CHUNK_OVERLAP", 150, 0, 1000),
        top_k=_env_int("TOP_K", 6, 1, 20),
        similarity_threshold=_env_float("SIMILARITY_THRESHOLD", 0.08, 0.0, 1.0),
        temperature=_env_float("TEMPERATURE", 0.2, 0.0, 1.0),
        max_tokens=_env_int("MAX_TOKENS", 1600, 200, 8000),
        max_file_size_mb=_env_int("MAX_FILE_SIZE_MB", 25, 1, 200),
        ocr_enabled=_env_bool("OCR_ENABLED", False),
        ocr_language=_env("OCR_LANGUAGE", "eng"),
        theme=_env("THEME", "light"),
    )


_settings: Settings | None = None


def get_settings(refresh: bool = False) -> Settings:
    global _settings
    if _settings is None or refresh:
        _settings = load_settings()
    return _settings


def reload_settings() -> Settings:
    load_dotenv(ENV_PATH, override=True)
    return get_settings(refresh=True)


def update_env(updates: dict[str, str]) -> None:
    """Persist settings without python-dotenv's os.replace (Windows-safe)."""
    if not ENV_PATH.exists() and ENV_EXAMPLE_PATH.exists():
        ENV_PATH.write_text(ENV_EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    ENV_PATH.touch(exist_ok=True)

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    for key, raw_value in updates.items():
        value = str(raw_value).strip()
        os.environ[key] = value
        pattern = re.compile(rf"^\s*(?:export\s+)?{re.escape(key)}\s*=.*$")
        for i, line in enumerate(lines):
            if pattern.match(line):
                lines[i] = f"{key}={value}"
                break
        else:
            lines.append(f"{key}={value}")
    new_content = "\n".join(lines).rstrip() + "\n"

    tmp_path = ENV_PATH.with_suffix(".env.tmp")
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            tmp_path.write_text(new_content, encoding="utf-8")
            os.replace(tmp_path, ENV_PATH)
            last_err = None
            break
        except PermissionError as exc:
            last_err = exc
            time.sleep(0.1 * (attempt + 1))
    if last_err is not None:
        try:
            ENV_PATH.write_text(new_content, encoding="utf-8")
        except Exception as exc:
            raise PermissionError(f"Could not update .env at {ENV_PATH}. Close any program locking it and retry.") from exc
    try:
        if tmp_path.exists():
            tmp_path.unlink()
    except OSError:
        pass
