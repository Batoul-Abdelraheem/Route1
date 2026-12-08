"""Streaming variant of Stage 6 (plain-text chunks)."""

from __future__ import annotations

from typing import Iterator

from google import genai
from google.genai import types

from .stage5_retriever import RetrievedChunk
from .stage6_generator import (
    SYSTEM_PROMPT,
    GeminiGenerator,
    _format_context,
    detect_language,
    not_found_message,
)


def stream_answer(
    generator: GeminiGenerator,
    query: str,
    chunks: list[RetrievedChunk],
    api_key_override: str | None = None,
) -> Iterator[str]:
    lang = detect_language(query)
    api_key = (api_key_override or generator.default_api_key or "").strip()
    label = "Arabic (العربية)" if lang == "ar" else "English"
    prompt = (
        f"USER QUESTION LANGUAGE: {label}\n"
        f"USER QUESTION:\n{query.strip()}\n\n"
        f"RETRIEVED CONTEXT:\n{_format_context(chunks)}\n\n"
        f"Remember: Reply ONLY in {label} using ONLY the RETRIEVED CONTEXT. "
        f"If the context does not answer the question, reply ONLY with: {not_found_message(lang)}"
    )
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60000))
    try:
        for part in client.models.generate_content_stream(
            model=generator.model_name,
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.1),
        ):
            if part.text:
                yield part.text
    except Exception:
        yield "\n[error] generation failed"
