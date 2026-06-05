"""Extract plain text from uploaded files of many formats."""

from __future__ import annotations

import io

SUPPORTED_EXTENSIONS = {
    "pdf",
    "docx",
    "pptx",
    "xlsx",
    "txt",
    "rtf",
    "md",
    "csv",
    "jpg",
    "jpeg",
    "png",
    "bmp",
    "gif",
    "tiff",
    "webp",
}

IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "bmp", "gif", "tiff", "webp"}


def extension_of(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def extract_text(filename: str, data: bytes) -> str:
    """Dispatch extraction based on file extension. Returns plain text."""
    ext = extension_of(filename)
    if ext == "pdf":
        return _from_pdf(data)
    if ext == "docx":
        return _from_docx(data)
    if ext == "pptx":
        return _from_pptx(data)
    if ext == "xlsx":
        return _from_xlsx(data)
    if ext == "rtf":
        return _from_rtf(data)
    if ext in {"txt", "md", "csv"}:
        return _from_text(data)
    if ext in IMAGE_EXTENSIONS:
        return _from_image(data)
    # Unknown — best effort decode
    return _from_text(data)


def _from_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="ignore")


def _from_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts: list[str] = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(parts)


def _from_docx(data: bytes) -> str:
    import docx

    doc = docx.Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _from_pptx(data: bytes) -> str:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    parts: list[str] = []
    for i, slide in enumerate(prs.slides, start=1):
        parts.append(f"--- Slayd {i} ---")
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = "".join(run.text for run in para.runs).strip()
                    if text:
                        parts.append(text)
    return "\n".join(parts)


def _from_xlsx(data: bytes) -> str:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    parts: list[str] = []
    for ws in wb.worksheets:
        parts.append(f"--- Varaq: {ws.title} ---")
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None]
            if cells:
                parts.append(" | ".join(cells))
    wb.close()
    return "\n".join(parts)


def _from_rtf(data: bytes) -> str:
    from striprtf.striprtf import rtf_to_text

    return rtf_to_text(_from_text(data))


def _from_image(data: bytes) -> str:
    """OCR via pytesseract. Best effort — returns empty string if OCR unavailable."""
    try:
        import pytesseract
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        langs = "uzb_cyrl+uzb+eng+rus"
        try:
            return pytesseract.image_to_string(img, lang=langs)
        except Exception:
            return pytesseract.image_to_string(img)
    except Exception:
        return ""
