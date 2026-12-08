"""Turn a follow-up question into a standalone question using chat history."""

from __future__ import annotations

from google import genai
from google.genai import types

_SYSTEM = (
    "You rewrite follow-up questions for a university admissions search engine. "
    "Given the conversation and the latest user question, output ONE standalone question that "
    "contains every detail needed to understand it (university, faculty, student type, etc.) "
    "taken from the conversation. Keep the SAME language and dialect as the latest question. "
    "If the latest question is already standalone, output it unchanged. "
    "Output only the question text, nothing else. Never answer the question."
)


def rewrite_question(
    question: str,
    history: list[dict],
    api_key: str | None,
    model: str = "gemini-2.5-flash",
) -> str:
    """Return a standalone question; on any failure return the original question."""
    if not history or not api_key:
        return question
    try:
        convo = "\n".join(f"{t['role']}: {t['content']}" for t in history[-6:])
        prompt = f"CONVERSATION:\n{convo}\n\nLATEST QUESTION:\n{question.strip()}"
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20000))
        resp = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=_SYSTEM, temperature=0.0),
        )
        text = (resp.text or "").strip()
        return text if text and len(text) <= 500 else question
    except Exception:
        return question
