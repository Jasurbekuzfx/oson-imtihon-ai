"""Google Gemini (AI Studio) wrapper for embeddings and answer generation.

All functions degrade gracefully when no API key is configured: embeddings
return ``None`` (callers fall back to keyword search) and generation raises a
clear error that the API layer turns into a keyword-only answer.
"""

from __future__ import annotations

import functools

from . import config


class LLMUnavailable(RuntimeError):
    """Raised when generation is requested but no API key is configured."""


@functools.lru_cache(maxsize=1)
def _client():
    if not config.has_llm():
        return None
    from google import genai

    return genai.Client(api_key=config.GEMINI_API_KEY)


def embed_texts(texts: list[str], *, is_query: bool = False) -> list[list[float]] | None:
    """Embed a list of texts. Returns one vector per text, or ``None`` on failure."""
    client = _client()
    if client is None or not texts:
        return None
    from google.genai import types

    task = "RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
    vectors: list[list[float]] = []
    # Gemini embedding endpoint handles batches; chunk to stay within limits.
    for start in range(0, len(texts), 90):
        batch = texts[start : start + 90]
        try:
            result = client.models.embed_content(
                model=config.EMBEDDING_MODEL,
                contents=batch,
                config=types.EmbedContentConfig(task_type=task),
            )
        except Exception:
            return None
        for emb in result.embeddings:
            vectors.append(list(emb.values))
    if len(vectors) != len(texts):
        return None
    return vectors


def generate_answer(system_prompt: str, user_prompt: str) -> str:
    """Generate an answer, falling back across models on quota/availability errors."""
    client = _client()
    if client is None:
        raise LLMUnavailable("GEMINI_API_KEY sozlanmagan")
    from google.genai import types

    cfg = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.2,
    )
    models = [config.GENERATION_MODEL, *config.GENERATION_FALLBACKS]
    last_error: Exception | None = None
    for model in models:
        try:
            resp = client.models.generate_content(
                model=model, contents=user_prompt, config=cfg
            )
        except Exception as err:  # rate limit (429), unavailable (503), etc.
            last_error = err
            continue
        text = (resp.text or "").strip()
        if text:
            return text
        last_error = LLMUnavailable("Model bo'sh javob qaytardi")
    raise LLMUnavailable(f"Barcha modellar muvaffaqiyatsiz: {last_error}")
