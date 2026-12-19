"""OpenAI-compatible LLM client (OpenAI, Groq, custom endpoint)."""

from __future__ import annotations

import json
from typing import Any, Generator, Iterable

from openai import OpenAI

from config import Settings, get_settings


class LLMError(RuntimeError):
    pass


def get_client(settings: Settings | None = None) -> OpenAI:
    settings = settings or get_settings()
    if not settings.is_configured:
        raise LLMError("No LLM API key configured. Add GROQ_API_KEY or OPENAI_API_KEY in Settings or .env.")
    kwargs: dict[str, Any] = {"api_key": settings.api_key}
    if settings.base_url:
        kwargs["base_url"] = settings.base_url
    return OpenAI(**kwargs)


def chat_completion(
    messages: list[dict[str, str]],
    *,
    settings: Settings | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    model: str | None = None,
) -> str:
    settings = settings or get_settings()
    client = get_client(settings)
    limit = settings.max_tokens if max_tokens is None else max_tokens
    try:
        resp = client.chat.completions.create(
            model=model or settings.model,
            messages=messages,
            temperature=settings.temperature if temperature is None else temperature,
            max_tokens=limit,
        )
        content = (resp.choices[0].message.content or "").strip() if resp.choices else ""
        # Reasoning models can spend all tokens on reasoning and return empty content.
        if not content and settings.provider == "groq" and limit < 6000:
            resp = client.chat.completions.create(
                model=model or settings.model,
                messages=messages,
                temperature=settings.temperature if temperature is None else temperature,
                max_tokens=min(6000, max(limit * 3, 2000)),
            )
            content = (resp.choices[0].message.content or "").strip() if resp.choices else ""
        return content
    except Exception as exc:
        raise LLMError(f"LLM request failed: {exc}") from exc


def stream_chat_completion(
    messages: list[dict[str, str]],
    *,
    settings: Settings | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    model: str | None = None,
) -> Generator[str, None, None]:
    settings = settings or get_settings()
    client = get_client(settings)
    limit = settings.max_tokens if max_tokens is None else max_tokens
    temp = settings.temperature if temperature is None else temperature
    target_model = model or settings.model

    def open_stream(token_limit: int):
        return client.chat.completions.create(
            model=target_model,
            messages=messages,
            temperature=temp,
            max_tokens=token_limit,
            stream=True,
        )

    produced = False
    try:
        stream = open_stream(limit)
        for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            text = getattr(delta, "content", None) if delta else None
            if text:
                produced = True
                yield text

        # Reasoning models may consume the whole budget before emitting visible text.
        if not produced and settings.provider == "groq" and limit < 6000:
            retry_limit = min(6000, max(limit * 3, 2000))
            stream = open_stream(retry_limit)
            for chunk in stream:
                delta = chunk.choices[0].delta if chunk.choices else None
                text = getattr(delta, "content", None) if delta else None
                if text:
                    yield text
    except Exception as exc:
        raise LLMError(f"Streaming LLM request failed: {exc}") from exc


def extract_json_object(text: str) -> dict[str, Any] | list[Any] | None:
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    if "```" in text:
        for part in text.split("```"):
            part = part.strip()
            if part.lower().startswith("json"):
                part = part[4:].strip()
            try:
                return json.loads(part)
            except json.JSONDecodeError:
                continue
    for opener, closer in [("{", "}"), ("[", "]")]:
        start, end = text.find(opener), text.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                continue
    return None


def ensure_messages(system: str, user: str, history: Iterable[dict[str, str]] | None = None) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": system}]
    for item in history or []:
        if item.get("role") in {"user", "assistant"} and item.get("content"):
            messages.append({"role": item["role"], "content": str(item["content"])})
    messages.append({"role": "user", "content": user})
    return messages
