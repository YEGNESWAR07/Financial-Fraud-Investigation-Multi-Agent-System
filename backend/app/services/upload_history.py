"""Upload history persistence and serialization helpers."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import UploadHistory
from app.utils.config import KNOWLEDGE_PACK_DIR, PROJECT_ROOT

CASES_UPLOAD_ROOT = Path(PROJECT_ROOT) / "synthetic_data" / "uploads"
KNOWLEDGE_UPLOAD_ROOT = Path(KNOWLEDGE_PACK_DIR)


def record_upload(
    db: Session,
    *,
    category: str,
    filename: str,
    stored_path: str,
    size_bytes: int,
    rows_count: int | None = None,
    pages_count: int | None = None,
    text_chars: int | None = None,
) -> UploadHistory:
    """Add one accepted upload to the history table."""
    entry = UploadHistory(
        category=category,
        filename=filename,
        stored_path=stored_path,
        size_bytes=size_bytes,
        rows_count=rows_count,
        pages_count=pages_count,
        text_chars=text_chars,
    )
    db.add(entry)
    db.flush()
    return entry


def serialize_upload(entry: UploadHistory) -> dict[str, Any]:
    """Convert a history row into an API-safe dictionary."""
    return {
        "id": entry.id,
        "category": entry.category,
        "filename": entry.filename,
        "stored_path": entry.stored_path,
        "size_bytes": entry.size_bytes,
        "rows_count": entry.rows_count,
        "pages_count": entry.pages_count,
        "text_chars": entry.text_chars,
        "uploaded_at": entry.uploaded_at.isoformat() if entry.uploaded_at else None,
        "file_exists": os.path.exists(entry.stored_path),
    }


def safe_stored_path(entry: UploadHistory) -> Path:
    """Resolve a stored file and reject paths outside the allowed upload roots."""
    allowed_root = {
        "CASES": CASES_UPLOAD_ROOT,
        "KNOWLEDGE": KNOWLEDGE_UPLOAD_ROOT,
    }.get(entry.category)
    if allowed_root is None:
        raise ValueError("Unsupported upload category.")

    root = Path(allowed_root).resolve()
    target = Path(entry.stored_path).resolve()
    if target != root and root not in target.parents:
        raise ValueError("The stored file path is outside the allowed upload directory.")
    return target
