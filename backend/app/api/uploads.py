"""Upload history and stored-file management routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.models import UploadHistory
from app.rag.ingest import (
    clear_knowledge_index,
    ingest_knowledge_pack,
    restore_index_bytes,
    snapshot_index_bytes,
)
from app.rag.vector_store import (
    rebuild_lock,
    restore_active_pointer,
    restore_collection,
    snapshot_active_pointer,
    snapshot_collection,
)
from app.schemas.api_schemas import MessageResponse, UploadHistoryItem
from app.services.upload_history import safe_stored_path, serialize_upload
from app.utils.config import KNOWLEDGE_PACK_DIR
from app.utils.helpers import get_logger, safe_error_message

router = APIRouter(prefix="/uploads", tags=["Uploads"])
logger = get_logger(__name__)


def _record_or_404(db: Session, record_id: str) -> UploadHistory:
    record = db.query(UploadHistory).filter(UploadHistory.id == record_id).first()
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload history entry not found.",
        )
    return record


@router.get("/history", response_model=list[UploadHistoryItem])
def list_upload_history(db: Session = Depends(get_db)):
    """Return accepted uploads, newest first, with stored-file presence."""
    records = (
        db.query(UploadHistory)
        .order_by(UploadHistory.uploaded_at.desc(), UploadHistory.id.desc())
        .all()
    )
    return [UploadHistoryItem(**serialize_upload(record)) for record in records]


@router.delete("/history/{record_id}/file", response_model=MessageResponse)
def delete_uploaded_file(record_id: str, db: Session = Depends(get_db)):
    """Permanently delete an uploaded file and its history entry."""
    record = _record_or_404(db, record_id)
    try:
        target = safe_stored_path(record)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    filename = record.filename
    category = record.category
    backup: bytes | None = None
    if target.exists():
        try:
            backup = target.read_bytes()
            target.unlink()
        except OSError as exc:
            logger.error("Could not delete uploaded file %s: %s", target, exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="The stored file could not be deleted. Retry in a moment.",
            ) from exc

    vector_note = ""
    if category == "KNOWLEDGE":
        with rebuild_lock():
            index_snapshot = snapshot_collection()
            index_metadata_bytes = snapshot_index_bytes()
            active_pointer_bytes = snapshot_active_pointer()
            try:
                pdfs = list(Path(KNOWLEDGE_PACK_DIR).glob("*.pdf"))
                if pdfs:
                    result = ingest_knowledge_pack(force=True)
                    vectors = result.get("vectors_indexed", result.get("vector_count", 0))
                else:
                    result = clear_knowledge_index()
                    vectors = result.get("vector_count", 0)
                vector_note = f" Knowledge index now has {vectors} vectors."
            except Exception as exc:
                if backup is not None:
                    try:
                        target.write_bytes(backup)
                    except OSError:
                        logger.error("Could not restore uploaded file %s after index failure", target)
                try:
                    restore_active_pointer(active_pointer_bytes)
                    restore_index_bytes(index_metadata_bytes)
                except Exception:
                    logger.exception("Could not revert the knowledge index pointer metadata")
                try:
                    restore_collection(index_snapshot)
                except Exception:
                    logger.exception("Could not restore the knowledge index after delete failure")
                logger.error("Knowledge refresh after file delete failed: %s", exc)
                detail = safe_error_message(exc) or (
                    "The file was removed, but the knowledge index could not be refreshed. Use Ingest to retry."
                )
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=detail,
                ) from exc

    db.delete(record)
    db.commit()
    detail = f"Deleted the stored file '{filename}' from the backend."
    if category == "CASES":
        detail += " Imported database records remain unchanged."
    return MessageResponse(message=detail + vector_note)
