"""Configuration for Oson Imtihon AI."""

from __future__ import annotations

import os
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("OSON_DATA_DIR", BASE_DIR / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "oson.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Gemini / Google AI Studio
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GENERATION_MODEL = os.environ.get("OSON_GEN_MODEL", "gemini-2.5-flash")
EMBEDDING_MODEL = os.environ.get("OSON_EMBED_MODEL", "gemini-embedding-001")

# Models tried (in order) if the primary generation model is rate-limited /
# unavailable. Keeps the assistant responsive across free-tier quota limits.
GENERATION_FALLBACKS = [
    m.strip()
    for m in os.environ.get(
        "OSON_GEN_FALLBACKS", "gemini-2.5-flash-lite,gemini-flash-latest"
    ).split(",")
    if m.strip()
]

# RAG parameters
CHUNK_SIZE = int(os.environ.get("OSON_CHUNK_SIZE", "1100"))
CHUNK_OVERLAP = int(os.environ.get("OSON_CHUNK_OVERLAP", "150"))
TOP_K = int(os.environ.get("OSON_TOP_K", "6"))


def has_llm() -> bool:
    """Whether a Gemini API key is configured."""
    return bool(GEMINI_API_KEY)
