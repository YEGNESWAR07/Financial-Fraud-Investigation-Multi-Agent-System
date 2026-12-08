"""Validated PDF upload helpers for the local knowledge index."""

from __future__ import annotations

import os
import re
from typing import Any

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover - compatibility with older releases
    import fitz  # type: ignore

from app.utils.config import KNOWLEDGE_PACK_DIR

MAX_PDF_BYTES = 20 * 1024 * 1024


def safe_pdf_filename(filename: str | None) -> str:
    """Return a plain ASCII base name or reject the upload."""
    name = os.path.basename(filename or "")
    if not name or not re.fullmatch(r"[A-Za-z0-9._-]+", name):
        raise ValueError("Use a plain ASCII file name with letters, numbers, dots, dashes, or underscores.")
    if not name.lower().endswith(".pdf"):
        raise ValueError("Only .pdf files are accepted on the Knowledge page.")
    return name


def validate_pdf_upload(filename: str, content: bytes) -> dict[str, Any]:
    """Reject unreadable, empty, oversized, or non-ASCII PDFs."""
    if len(content) > MAX_PDF_BYTES:
        raise ValueError(f"'{filename}' is larger than the 20 MB limit.")
    if not content.startswith(b"%PDF-"):
        raise ValueError(f"'{filename}' is not a PDF file.")

    try:
        with fitz.open(stream=content, filetype="pdf") as document:
            page_count = document.page_count
            if page_count == 0:
                raise ValueError(f"'{filename}' has no pages.")
            text_chars = 0
            for page in document:
                text = page.get_text("text").strip()
                if not text:
                    continue
                if not text.isascii():
                    raise ValueError(f"'{filename}' must contain ASCII-only text.")
                text_chars += len(text)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"'{filename}' could not be opened as a PDF.") from exc

    if text_chars == 0:
        raise ValueError(f"'{filename}' has no extractable text.")
    return {"filename": filename, "pages": page_count, "text_chars": text_chars}


def save_pdf_uploads(
    uploads: list[tuple[str, bytes]],
    replace: bool = False,
) -> list[str]:
    """Persist validated PDFs after checking for duplicate names."""
    if not uploads:
        raise ValueError("No PDF files were supplied.")

    names = [name for name, _ in uploads]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate file names in one upload are not allowed.")

    os.makedirs(KNOWLEDGE_PACK_DIR, exist_ok=True)
    conflicts = [name for name in names if os.path.exists(os.path.join(KNOWLEDGE_PACK_DIR, name))]
    if conflicts and not replace:
        raise ValueError(
            "These files already exist: " + ", ".join(conflicts)
            + ". Enable Replace existing files to overwrite them."
        )

    saved: list[str] = []
    for name, content in uploads:
        target = os.path.join(KNOWLEDGE_PACK_DIR, name)
        with open(target, "wb") as handle:
            handle.write(content)
        saved.append(target)
    return saved
