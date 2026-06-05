"""Smoke tests that run without any API key (keyword fallback path)."""

from __future__ import annotations

import importlib
import os

import pytest


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OSON_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    # Reimport modules so they pick up the temp data dir / no-key config.
    import app.config as config_mod

    importlib.reload(config_mod)
    import app.database as db_mod

    importlib.reload(db_mod)
    for name in ("app.llm", "app.rag", "app.answering", "app.main"):
        importlib.reload(importlib.import_module(name))

    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def test_status_no_key(client):
    resp = client.get("/api/status")
    assert resp.status_code == 200
    assert resp.json()["has_llm"] is False


def test_subject_crud_and_isolation(client):
    a = client.post("/api/subjects", json={"name": "Fizika"}).json()
    b = client.post("/api/subjects", json={"name": "Matematika"}).json()
    assert a["name"] == "Fizika"

    # duplicate rejected
    assert client.post("/api/subjects", json={"name": "Fizika"}).status_code == 409

    subjects = client.get("/api/subjects").json()
    assert {s["name"] for s in subjects} == {"Fizika", "Matematika"}

    # delete one
    assert client.delete(f"/api/subjects/{b['id']}").status_code == 204
    assert len(client.get("/api/subjects").json()) == 1


def test_upload_index_and_ask(client):
    sid = client.post("/api/subjects", json={"name": "Fizika"}).json()["id"]
    content = (
        "Nyutonning birinchi qonuni: jismga tashqi kuch ta'sir qilmasa, u tinch "
        "holatda yoki to'g'ri chiziqli tekis harakatda qoladi. Bu inersiya qonuni."
    ).encode("utf-8")
    resp = client.post(
        f"/api/subjects/{sid}/upload",
        files={"files": ("fizika.txt", content, "text/plain")},
    )
    assert resp.status_code == 200
    info = resp.json()["files"][0]
    assert info["num_chunks"] >= 1

    files = client.get(f"/api/subjects/{sid}/files").json()
    assert len(files) == 1

    # Ask something present in the material -> keyword fallback returns excerpts.
    ans = client.post(
        f"/api/subjects/{sid}/ask",
        json={"question": "Nyutonning birinchi qonuni nima?", "mode": "open"},
    ).json()
    assert ans["used_llm"] is False
    assert "inersiya" in ans["answer"].lower() or "nyuton" in ans["answer"].lower()


def test_ask_empty_base_returns_not_found(client):
    sid = client.post("/api/subjects", json={"name": "Bo'sh"}).json()["id"]
    ans = client.post(
        f"/api/subjects/{sid}/ask",
        json={"question": "Test savol", "mode": "auto"},
    ).json()
    assert ans["answer"].startswith("Yuklangan materiallarda")


def test_chunking():
    from app.rag import chunk_text

    text = "\n\n".join(f"Paragraf {i} matni." for i in range(50))
    chunks = chunk_text(text, size=200, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 220 for c in chunks)
