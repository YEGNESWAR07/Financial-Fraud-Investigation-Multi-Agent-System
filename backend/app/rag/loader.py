"""
PDF loading for the RAG pipeline.

Uses PyMuPDF to extract page-level text from approved knowledge documents.
Page numbers are preserved so every retrieved chunk can be cited precisely.
"""

from __future__ import annotations

import glob
import os
from typing import Any

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover - compatibility with older releases
    import fitz  # type: ignore

from app.utils.config import KNOWLEDGE_PACK_DIR
from app.utils.helpers import get_logger

logger = get_logger(__name__)


def load_documents(directory: str = KNOWLEDGE_PACK_DIR) -> list[dict[str, Any]]:
    """Extract one text record per non-empty PDF page."""
    if not os.path.isdir(directory):
        raise FileNotFoundError(f"Knowledge pack directory not found: {directory}")

    pdf_paths = sorted(glob.glob(os.path.join(directory, "*.pdf")))
    if not pdf_paths:
        raise FileNotFoundError(f"No PDF files found in {directory}")

    documents: list[dict[str, Any]] = []
    for path in pdf_paths:
        source_document = os.path.basename(path)
        with fitz.open(path) as pdf:
            page_count = pdf.page_count
            for page_index, page in enumerate(pdf, start=1):
                text = page.get_text("text").strip()
                if not text:
                    continue
                documents.append({
                    "source_document": source_document,
                    "source": source_document,
                    "file_path": path,
                    "page_number": page_index,
                    "page": page_index,
                    "text": text,
                })
        logger.info("Loaded %s (%d pages)", source_document, page_count)

    if not documents:
        raise ValueError("No extractable text found in the knowledge pack")
    return documents


def load_document_names(directory: str = KNOWLEDGE_PACK_DIR) -> list[str]:
    """Return the sorted names of approved PDFs in the knowledge pack."""
    return [os.path.basename(p) for p in sorted(glob.glob(os.path.join(directory, "*.pdf")))]
