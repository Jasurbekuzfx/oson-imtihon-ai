# Oson Imtihon AI 🎓

Professional ta'limiy sun'iy intellekt yordamchisi. Foydalanuvchi yuklagan o'quv
materiallarini fanlar bo'yicha alohida bilim bazalariga ajratadi va imtihon
vaqtida savollarga **faqat shu fan materiallari asosida** aniq javob topib beradi.

## Imkoniyatlar

- **Fanlarni boshqarish** — har bir fan mustaqil bilim bazasi, aralashtirilmaydi.
- **Ko'p formatli fayl** — PDF, DOCX, PPTX, XLSX, TXT, RTF, CSV/MD va rasm
  (JPG/PNG/JPEG → OCR).
- **RAG indeks** — matn bo'laklarga bo'linadi, Gemini embeddinglari bilan
  indekslanadi; kalit bo'lmasa kalit so'zli (keyword) qidiruvga o'tadi.
- **Imtihon rejimlari** — Avtomatik, Test, Izohli test, Ochiq savol,
  *Faqat javoblar*, *Hammasini ishla*.
- **Aniqlik qoidasi** — javob bazada bo'lmasa:
  `Yuklangan materiallarda ushbu savol uchun aniq javob topilmadi.`

## Texnologiyalar

- Backend: **FastAPI** + **SQLite**
- AI: **Google Gemini (AI Studio)** — `gemini-2.0-flash` (javob),
  `text-embedding-004` (qidiruv)
- Frontend: statik HTML + Tailwind (CDN) + vanilla JS

## Ishga tushirish (lokal)

```bash
pip install -e .
export GEMINI_API_KEY="<google-ai-studio-kaliti>"   # ixtiyoriy
uvicorn app.main:app --reload --port 8000
```

So'ng brauzerda `http://localhost:8000` ni oching.

### OCR (rasmlar uchun)

Rasm fayllaridan matn olish uchun `tesseract` o'rnatilgan bo'lishi kerak:

```bash
sudo apt-get install -y tesseract-ocr tesseract-ocr-uzb tesseract-ocr-rus
```

## Muhit o'zgaruvchilari

| O'zgaruvchi | Tavsif | Standart |
|---|---|---|
| `GEMINI_API_KEY` | Google AI Studio kaliti (ixtiyoriy) | — |
| `OSON_GEN_MODEL` | Generatsiya modeli | `gemini-2.0-flash` |
| `OSON_EMBED_MODEL` | Embedding modeli | `text-embedding-004` |
| `OSON_DATA_DIR` | Ma'lumotlar papkasi | `./data` |
| `OSON_CHUNK_SIZE` | Chunk hajmi | `1100` |
| `OSON_TOP_K` | Qidiruvda olinadigan bo'laklar | `6` |

## API

| Metod | Yo'l | Tavsif |
|---|---|---|
| `GET` | `/api/status` | AI holati |
| `GET/POST` | `/api/subjects` | Fanlar ro'yxati / yaratish |
| `DELETE` | `/api/subjects/{id}` | Fanni o'chirish |
| `POST` | `/api/subjects/{id}/upload` | Fayl yuklash + indekslash |
| `GET/DELETE` | `/api/subjects/{id}/files[/{fid}]` | Fayllar |
| `POST` | `/api/subjects/{id}/ask` | Savolga javob |
