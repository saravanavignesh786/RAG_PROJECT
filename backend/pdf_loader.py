"""PDF loading and text extraction with page metadata."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import fitz

from config import Settings, get_settings


class PDFLoadError(RuntimeError):
    pass


def _clean_text(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


def _ocr_page(page: fitz.Page, language: str) -> str:
    try:
        import pytesseract
        from PIL import Image
    except Exception:
        return ""
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    try:
        return _clean_text(pytesseract.image_to_string(img, lang=language))
    except Exception:
        return ""


def validate_pdf_upload(filename: str, size_bytes: int, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    if not filename.lower().endswith(".pdf"):
        raise PDFLoadError("Unsupported file type. Please upload a PDF.")
    if size_bytes <= 0:
        raise PDFLoadError("The uploaded file is empty.")
    if size_bytes > settings.max_file_size_bytes:
        raise PDFLoadError(f"File too large. Maximum allowed size is {settings.max_file_size_mb} MB.")


def load_pdf(path: str | Path, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    path = Path(path)
    if not path.exists():
        raise PDFLoadError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise PDFLoadError("Only PDF files are supported.")
    try:
        doc = fitz.open(path)
    except Exception as exc:
        raise PDFLoadError(f"Could not open PDF: {exc}") from exc

    pages: list[dict[str, Any]] = []
    try:
        for index, page in enumerate(doc, start=1):
            text = _clean_text(page.get_text("text") or "")
            if len(text) < 40 and settings.ocr_enabled:
                ocr = _ocr_page(page, settings.ocr_language)
                if len(ocr) > len(text):
                    text = ocr
            pages.append({"page_number": index, "text": text, "char_count": len(text)})
    finally:
        doc.close()

    full_text = "\n\n".join(p["text"] for p in pages if p["text"])
    return {
        "path": str(path), "filename": path.name, "page_count": len(pages),
        "pages": pages, "full_text": full_text, "total_chars": len(full_text),
    }


def extract_preview(document: dict[str, Any], max_chars: int = 500) -> str:
    text = re.sub(r"\s+", " ", (document.get("full_text") or "").strip())
    return text[:max_chars]
