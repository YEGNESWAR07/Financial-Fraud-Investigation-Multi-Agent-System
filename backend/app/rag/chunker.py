"""
Chunking for approved PDF text.

Uses RecursiveCharacterTextSplitter with the specified settings:
chunk_size=600 characters and chunk_overlap=100 characters.
"""

from __future__ import annotations

import re
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.utils.config import CHUNK_OVERLAP, CHUNK_SIZE
from app.utils.helpers import get_logger

logger = get_logger(__name__)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "document"


def chunk_documents(
    documents: list[dict[str, Any]],
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[dict[str, Any]]:
    """Split page-level documents into citation-ready chunks."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[dict[str, Any]] = []
    for document in documents:
        source = document["source_document"]
        page_number = int(document["page_number"])
        pieces = splitter.split_text(document["text"])
        for chunk_index, content in enumerate(pieces):
            cleaned = content.strip()
            if not cleaned:
                continue
            chunk_id = (
                f"{_slugify(source)}:p{page_number:03d}:c{chunk_index:03d}"
            )
            metadata = {
                "chunk_id": chunk_id,
                "source_document": source,
                "source": source,
                "page_number": page_number,
                "page": page_number,
                "file_path": document.get("file_path", ""),
            }
            chunks.append({
                "chunk_id": chunk_id,
                "content": cleaned,
                "metadata": metadata,
            })

    logger.info("Created %d chunks from %d pages", len(chunks), len(documents))
    return chunks
