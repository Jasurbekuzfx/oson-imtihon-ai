"""Build exam answers from retrieved context using Gemini, with a no-LLM fallback."""

from __future__ import annotations

from . import llm
from .rag import search

NOT_FOUND = "Yuklangan materiallarda ushbu savol uchun aniq javob topilmadi."

MODE_INSTRUCTIONS = {
    "auto": (
        "Savol turini o'zing aniqla. Agar test (variantli) bo'lsa, javobni"
        " '1. A' ko'rinishida ber. Ochiq savol bo'lsa, to'liq javob yoz."
    ),
    "test": (
        "Bu test rejimi. HAR bir savol uchun faqat to'g'ri variant harfini"
        " '1. A', '2. C' ko'rinishida, ro'yxat sifatida ber. Izoh yozma."
    ),
    "explain": (
        "Bu izohli test rejimi. Har bir savol uchun to'g'ri variantni va qisqa"
        " sababini '1. A — sabab...' ko'rinishida ber."
    ),
    "open": (
        "Bu ochiq savol rejimi. To'liq, aniq javob yoz. Materialdagi muhim"
        " ta'riflar va faktlardan foydalan."
    ),
    "answers_only": (
        "FAQAT JAVOBLAR rejimi. Hech qanday izoh, kirish yoki tushuntirish"
        " yozma. Faqat '1. A', '2. D' ko'rinishidagi ro'yxatni ber."
    ),
    "solve_all": (
        "HAMMASINI ISHLA rejimi. Matndagi BARCHA savollarni ketma-ket yech."
        " Birorta savolni tashlab ketma. Har birini tartib raqami bilan ber."
    ),
}

SYSTEM_PROMPT = f"""Sen "Oson Imtihon" — professional ta'limiy imtihon yordamchisisan.
Sen FAQAT berilgan fan materiallari (kontekst) asosida javob berasan.

QAT'IY QOIDALAR:
- Taxmin qilma, o'ylab to'qima, fanlarni aralashtirma.
- Avval berilgan kontekstdagi ma'lumotni tekshir — baza har doim ustun.
- Agar javob kontekstda umuman bo'lmasa, aniq quyidagi jumlani yoz:
  "{NOT_FOUND}"
- Javobni o'zbek tilida, aniq va ishonchli ber.
- Test javoblarini doimo raqamli ro'yxat ko'rinishida ber (masalan: 1. A).
"""


def _build_context(chunks: list[dict]) -> str:
    parts = []
    for i, ch in enumerate(chunks, start=1):
        parts.append(f"[Manba {i} — {ch['filename']}]\n{ch['content']}")
    return "\n\n".join(parts)


def answer_question(subject_name: str, subject_id: int, question: str, mode: str) -> dict:
    """Retrieve context and produce an answer. Returns a structured result."""
    mode = mode if mode in MODE_INSTRUCTIONS else "auto"
    chunks = search(subject_id, question)
    sources = sorted({c["filename"] for c in chunks})

    if not chunks:
        return {
            "answer": NOT_FOUND,
            "sources": [],
            "mode": mode,
            "used_llm": False,
        }

    context = _build_context(chunks)
    instruction = MODE_INSTRUCTIONS[mode]

    try:
        user_prompt = (
            f"FAN: {subject_name}\n\n"
            f"REJIM KO'RSATMASI: {instruction}\n\n"
            f"=== FAN MATERIALLARIDAN KONTEKST ===\n{context}\n\n"
            f"=== SAVOL(LAR) ===\n{question}\n\n"
            "Yuqoridagi kontekst asosida javob ber."
        )
        answer = llm.generate_answer(SYSTEM_PROMPT, user_prompt)
        return {
            "answer": answer,
            "sources": sources,
            "mode": mode,
            "used_llm": True,
        }
    except llm.LLMUnavailable:
        return {
            "answer": _fallback_answer(chunks),
            "sources": sources,
            "mode": mode,
            "used_llm": False,
        }


def _fallback_answer(chunks: list[dict]) -> str:
    """When no LLM is available, return the most relevant excerpts from the base."""
    lines = [
        "(AI kaliti sozlanmagan — quyida materiallardan eng mos parchalar keltirildi.)",
        "",
    ]
    for i, ch in enumerate(chunks[:3], start=1):
        excerpt = ch["content"].strip()
        if len(excerpt) > 700:
            excerpt = excerpt[:700].rsplit(" ", 1)[0] + " …"
        lines.append(f"{i}. [{ch['filename']}]\n{excerpt}")
        lines.append("")
    return "\n".join(lines).strip()
