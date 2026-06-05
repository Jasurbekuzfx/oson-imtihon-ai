"""FastAPI application for Oson Imtihon AI."""

from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import answering, config, parsing, rag
from .database import get_conn, init_db
from .models import (
    AskRequest,
    AskResponse,
    FileOut,
    StatusOut,
    SubjectCreate,
    SubjectOut,
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Oson Imtihon AI", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/status", response_model=StatusOut)
def status() -> StatusOut:
    return StatusOut(
        has_llm=config.has_llm(),
        generation_model=config.GENERATION_MODEL,
        embedding_model=config.EMBEDDING_MODEL,
    )


# ---------------------------------------------------------------------------
# Subjects
# ---------------------------------------------------------------------------
def _subject_row_to_out(row) -> SubjectOut:
    return SubjectOut(
        id=row["id"],
        name=row["name"],
        created_at=row["created_at"],
        num_files=row["num_files"],
        num_chunks=row["num_chunks"],
    )


@app.get("/api/subjects", response_model=list[SubjectOut])
def list_subjects() -> list[SubjectOut]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.name, s.created_at,
                   (SELECT COUNT(*) FROM files f WHERE f.subject_id = s.id) AS num_files,
                   (SELECT COUNT(*) FROM chunks c WHERE c.subject_id = s.id) AS num_chunks
            FROM subjects s ORDER BY s.name COLLATE NOCASE
            """
        ).fetchall()
    return [_subject_row_to_out(r) for r in rows]


@app.post("/api/subjects", response_model=SubjectOut, status_code=201)
def create_subject(payload: SubjectCreate) -> SubjectOut:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Fan nomi bo'sh bo'lmasligi kerak")
    with get_conn() as conn:
        try:
            cur = conn.execute("INSERT INTO subjects (name) VALUES (?)", (name,))
            conn.commit()
        except sqlite3.IntegrityError as err:
            raise HTTPException(status_code=409, detail="Bu fan allaqachon mavjud") from err
        sid = cur.lastrowid
        row = conn.execute(
            """
            SELECT s.id, s.name, s.created_at, 0 AS num_files, 0 AS num_chunks
            FROM subjects s WHERE s.id = ?
            """,
            (sid,),
        ).fetchone()
    return _subject_row_to_out(row)


def _get_subject_or_404(subject_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Fan topilmadi")
    return row


@app.delete("/api/subjects/{subject_id}", status_code=204)
def delete_subject(subject_id: int) -> None:
    _get_subject_or_404(subject_id)
    with get_conn() as conn:
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        conn.commit()


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------
@app.get("/api/subjects/{subject_id}/files", response_model=list[FileOut])
def list_files(subject_id: int) -> list[FileOut]:
    _get_subject_or_404(subject_id)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM files WHERE subject_id = ? ORDER BY created_at DESC",
            (subject_id,),
        ).fetchall()
    return [
        FileOut(
            id=r["id"],
            filename=r["filename"],
            filetype=r["filetype"],
            num_chars=r["num_chars"],
            num_chunks=r["num_chunks"],
            created_at=r["created_at"],
        )
        for r in rows
    ]


@app.post("/api/subjects/{subject_id}/upload")
async def upload_files(subject_id: int, files: list[UploadFile] = File(...)) -> dict:
    _get_subject_or_404(subject_id)
    results = []
    for upload in files:
        data = await upload.read()
        ext = parsing.extension_of(upload.filename or "")
        text = parsing.extract_text(upload.filename or "fayl", data)
        num_chars = len(text.strip())

        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO files (subject_id, filename, filetype, num_chars)"
                " VALUES (?, ?, ?, ?)",
                (subject_id, upload.filename or "fayl", ext or "noma'lum", num_chars),
            )
            conn.commit()
            file_id = cur.lastrowid

        num_chunks = rag.index_file(subject_id, file_id, text) if num_chars else 0
        with get_conn() as conn:
            conn.execute(
                "UPDATE files SET num_chunks = ? WHERE id = ?", (num_chunks, file_id)
            )
            conn.commit()

        status_text = "ok"
        if num_chars == 0:
            status_text = (
                "matn topilmadi (rasm bo'lsa OCR ishlamagan bo'lishi mumkin)"
                if ext in parsing.IMAGE_EXTENSIONS
                else "matn topilmadi"
            )
        results.append(
            {
                "filename": upload.filename,
                "filetype": ext,
                "num_chars": num_chars,
                "num_chunks": num_chunks,
                "status": status_text,
            }
        )
    return {"files": results}


@app.delete("/api/subjects/{subject_id}/files/{file_id}", status_code=204)
def delete_file(subject_id: int, file_id: int) -> None:
    _get_subject_or_404(subject_id)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM files WHERE id = ? AND subject_id = ?", (file_id, subject_id)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Fayl topilmadi")
        conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
        conn.commit()


# ---------------------------------------------------------------------------
# Ask / Exam
# ---------------------------------------------------------------------------
@app.post("/api/subjects/{subject_id}/ask", response_model=AskResponse)
def ask(subject_id: int, payload: AskRequest) -> AskResponse:
    subject = _get_subject_or_404(subject_id)
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Savol bo'sh bo'lmasligi kerak")
    result = answering.answer_question(
        subject_name=subject["name"],
        subject_id=subject_id,
        question=question,
        mode=payload.mode,
    )
    return AskResponse(**result)


# ---------------------------------------------------------------------------
# Frontend (static)
# ---------------------------------------------------------------------------
@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
