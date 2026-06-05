"""Pydantic request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SubjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)


class SubjectOut(BaseModel):
    id: int
    name: str
    created_at: str
    num_files: int
    num_chunks: int


class FileOut(BaseModel):
    id: int
    filename: str
    filetype: str
    num_chars: int
    num_chunks: int
    created_at: str


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    mode: str = "auto"


class AskResponse(BaseModel):
    answer: str
    sources: list[str]
    mode: str
    used_llm: bool


class StatusOut(BaseModel):
    has_llm: bool
    generation_model: str
    embedding_model: str
