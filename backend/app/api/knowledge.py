"""Knowledge pack / RAG management API routes."""

from __future__ import annotations

import json
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.rag.ingest import (
    INDEX_METADATA_PATH,
    ingest_knowledge_pack,
    restore_index_bytes,
    snapshot_index_bytes,
)
from app.rag.rag_service import RAGService
from app.rag.vector_store import (
    get_index_stats,
    rebuild_lock,
    restore_active_pointer,
    restore_collection,
    snapshot_active_pointer,
    snapshot_collection,
)
from app.schemas.api_schemas import (
    FileUploadResult,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    KnowledgeStatusResponse,
    KnowledgeUploadResponse,
    MessageResponse,
)
from app.services.knowledge_upload import (
    safe_pdf_filename,
    save_pdf_uploads,
    validate_pdf_upload,
)
from app.services.upload_history import record_upload
from app.utils.config import KNOWLEDGE_PACK_DIR
from app.utils.helpers import get_logger, safe_error_message

router = APIRouter(prefix="/knowledge", tags=["Knowledge"])
rag_service = RAGService()
logger = get_logger(__name__)


def _read_index_documents() -> list[dict]:
    """Read document metadata from disk without touching the vector store."""
    if not os.path.exists(INDEX_METADATA_PATH):
        return []
    try:
        with open(INDEX_METADATA_PATH, "r", encoding="utf-8") as f:
            return json.load(f).get("documents", [])
    except (OSError, ValueError):
        return []


@router.get("/status", response_model=KnowledgeStatusResponse)
def knowledge_status():
    """Report index status cheaply. Never starts ingestion or loads a model."""
    try:
        stats = get_index_stats()
        vector_count = int(stats.get("vector_count", 0))
        collection_name = stats.get("collection_name", "")
        persist_directory = stats.get("persist_directory", "")
        index_status = "ready" if vector_count > 0 else "empty"
    except Exception as exc:  # ChromaDB may be unavailable or locked by another process
        logger.warning("Knowledge index status unavailable: %s", exc)
        collection_name = persist_directory = ""
        vector_count = 0
        index_status = "unavailable"
        documents = _read_index_documents()
        return KnowledgeStatusResponse(
            status=index_status,
            collection_name=collection_name,
            persist_directory=persist_directory,
            vector_count=vector_count,
            documents=documents,
        )

    return KnowledgeStatusResponse(
        status=index_status,
        collection_name=collection_name,
        persist_directory=persist_directory,
        vector_count=vector_count,
        documents=_read_index_documents(),
    )


@router.post("/ingest", response_model=MessageResponse)
def ingest_knowledge(force: bool = False):
    """Ensure the PDF knowledge index exists (or rebuild it when forced)."""
    try:
        result = ingest_knowledge_pack(force=force)
    except Exception as exc:
        logger.error("Knowledge ingestion failed: %s", exc)
        detail = safe_error_message(exc) or (
            "Knowledge ingestion failed. Check the bundled PDFs and retry."
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
        ) from exc

    count = result.get("vectors_indexed", result.get("vector_count", 0))
    action = "rebuilt" if force and result.get("status") == "indexed" else "ready"
    return MessageResponse(
        message=f"Knowledge index {action} with {count} vectors from {KNOWLEDGE_PACK_DIR}."
    )


@router.post("/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge(
    files: list[UploadFile] = File(...),
    replace: bool = Form(False),
    db: Session = Depends(get_db),
):
    """Validate uploaded PDFs, save them, and rebuild the local search index."""
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one PDF file to upload.",
        )

    prepared: list[tuple[str, bytes, dict]] = []
    try:
        for upload in files:
            filename = safe_pdf_filename(upload.filename)
            content = await upload.read()
            info = validate_pdf_upload(filename, content)
            prepared.append((filename, content, info))

        previous: dict[str, bytes] = {}
        for filename, _, _ in prepared:
            target = os.path.join(KNOWLEDGE_PACK_DIR, filename)
            if os.path.exists(target):
                with open(target, "rb") as handle:
                    previous[filename] = handle.read()

        with rebuild_lock():
            index_snapshot = snapshot_collection()
            index_metadata_bytes = snapshot_index_bytes()
            active_pointer_bytes = snapshot_active_pointer()
            save_pdf_uploads(
                [(name, content) for name, content, _ in prepared], replace=replace
            )

            try:
                result = ingest_knowledge_pack(force=True)
                for filename, content, info in prepared:
                    record_upload(
                        db,
                        category="KNOWLEDGE",
                        filename=filename,
                        stored_path=os.path.join(KNOWLEDGE_PACK_DIR, filename),
                        size_bytes=len(content),
                        pages_count=info["pages"],
                        text_chars=info["text_chars"],
                    )
                db.commit()
            except Exception as exc:
                db.rollback()
                for filename, content, _ in prepared:
                    target = os.path.join(KNOWLEDGE_PACK_DIR, filename)
                    if filename in previous:
                        with open(target, "wb") as handle:
                            handle.write(previous[filename])
                    elif os.path.exists(target):
                        os.remove(target)
                try:
                    restore_active_pointer(active_pointer_bytes)
                    restore_index_bytes(index_metadata_bytes)
                except Exception:
                    logger.exception("Could not revert the knowledge index pointer metadata")
                try:
                    restore_collection(index_snapshot)
                except Exception:
                    logger.exception("Could not restore the knowledge index after upload failure")
                raise exc
    except ValueError as exc:
        # These messages are authored by the upload validators and are safe to
        # show directly; they guide the user on format, size, and overwrite rules.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)[:240],
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Knowledge PDF upload failed: %s", exc)
        detail = safe_error_message(exc) or (
            "The PDF upload could not be indexed. Check the files and retry."
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
        ) from exc
    finally:
        for upload in files:
            await upload.close()

    vector_count = int(result.get("vectors_indexed", result.get("vector_count", 0)))
    message = (
        f"Uploaded {len(prepared)} PDF file(s) and rebuilt the knowledge index "
        f"with {vector_count} vectors."
    )
    return KnowledgeUploadResponse(
        status="ready",
        message=message,
        files=[
            FileUploadResult(
                filename=info["filename"],
                pages=info["pages"],
                text_chars=info["text_chars"],
            )
            for _, _, info in prepared
        ],
        vector_count=vector_count,
    )


@router.post("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(payload: KnowledgeSearchRequest):
    # Do not auto-ingest inside a search request: building 108 embeddings on a
    # cold start can take minutes and made the UI time out. Use /ingest instead.
    try:
        vector_count = get_index_stats().get("vector_count", 0)
    except Exception as exc:
        logger.error("Knowledge index status check failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The knowledge index is temporarily unavailable. Retry in a moment.",
        ) from exc
    if vector_count == 0:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The knowledge index is empty. Use the Ingest button first.",
        )
    try:
        results = rag_service.retrieve(payload.query, top_k=payload.top_k)
    except Exception as exc:
        logger.error("Knowledge retrieval request failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Knowledge retrieval is temporarily unavailable. Retry in a moment.",
        ) from exc
    return KnowledgeSearchResponse(query=payload.query, results=results)
