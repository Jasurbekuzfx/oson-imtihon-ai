"""Chunking, indexing and retrieval (RAG) per subject.

Uses Gemini embeddings when available; otherwise falls back to a keyword
overlap score so the app remains fully functional without an API key.
"""

from __future__ import annotations

import json
import re

import numpy as np

from . import config, llm
from .database import get_conn

_WORD_RE = re.compile(r"\w+", re.UNICODE)


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph boundaries."""
    size = size or config.CHUNK_SIZE
    overlap = overlap or config.CHUNK_OVERLAP
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    buf = ""
    for para in paragraphs:
        if len(buf) + len(para) + 2 <= size:
            buf = f"{buf}\n\n{para}" if buf else para
        else:
            if buf:
                chunks.append(buf)
            if len(para) <= size:
                buf = para
            else:
                # Hard-split overly long paragraph with overlap
                start = 0
                while start < len(para):
                    chunks.append(para[start : start + size])
                    start += size - overlap
                buf = ""
    if buf:
        chunks.append(buf)
    return [c.strip() for c in chunks if c.strip()]


def index_file(subject_id: int, file_id: int, text: str) -> int:
    """Chunk and store text for a file, embedding when possible. Returns chunk count."""
    chunks = chunk_text(text)
    if not chunks:
        return 0

    vectors = llm.embed_texts(chunks, is_query=False)
    with get_conn() as conn:
        for idx, content in enumerate(chunks):
            emb_json = json.dumps(vectors[idx]) if vectors is not None else None
            conn.execute(
                "INSERT INTO chunks (subject_id, file_id, chunk_index, content, embedding)"
                " VALUES (?, ?, ?, ?, ?)",
                (subject_id, file_id, idx, content, emb_json),
            )
        conn.commit()
    return len(chunks)


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in _WORD_RE.findall(text) if len(t) > 2}


def _keyword_score(query_tokens: set[str], content: str) -> float:
    if not query_tokens:
        return 0.0
    content_tokens = _tokens(content)
    if not content_tokens:
        return 0.0
    overlap = query_tokens & content_tokens
    return len(overlap) / (len(query_tokens) ** 0.5)


def search(subject_id: int, query: str, top_k: int | None = None) -> list[dict]:
    """Return the most relevant chunks for a query within a subject."""
    top_k = top_k or config.TOP_K
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT c.id, c.content, c.embedding, f.filename"
            " FROM chunks c JOIN files f ON f.id = c.file_id"
            " WHERE c.subject_id = ?",
            (subject_id,),
        ).fetchall()
    if not rows:
        return []

    query_vec = llm.embed_texts([query], is_query=True)
    results: list[dict]
    if query_vec is not None and all(r["embedding"] for r in rows):
        q = np.asarray(query_vec[0], dtype=np.float32)
        q_norm = float(np.linalg.norm(q)) or 1.0
        scored = []
        for r in rows:
            v = np.asarray(json.loads(r["embedding"]), dtype=np.float32)
            denom = (float(np.linalg.norm(v)) or 1.0) * q_norm
            score = float(np.dot(q, v) / denom)
            scored.append((score, r))
        scored.sort(key=lambda x: x[0], reverse=True)
        results = [
            {"content": r["content"], "filename": r["filename"], "score": s}
            for s, r in scored[:top_k]
        ]
    else:
        query_tokens = _tokens(query)
        scored = [(_keyword_score(query_tokens, r["content"]), r) for r in rows]
        scored.sort(key=lambda x: x[0], reverse=True)
        results = [
            {"content": r["content"], "filename": r["filename"], "score": s}
            for s, r in scored[:top_k]
            if s > 0
        ]
    return results
