"""
Knowledge-pack ingestion orchestration.

Pipeline: PDFs -> PyMuPDF -> chunking -> local embeddings -> ChromaDB.
The generated metadata file records the exact configuration used for audit.
A rebuild is staged in a new generation collection, verified, and published
with one atomic pointer replacement.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.database.connection import SessionLocal, create_all_tables
from app.models.models import PolicySource
from app.rag.chunker import chunk_documents
from app.rag.embedder import embed_texts, embedding_config
from app.rag.loader import load_documents
from app.rag.vector_store import (
    cleanup_superseded_generations,
    collection_count,
    create_staging_collection,
    drop_collection,
    rebuild_lock,
    reset_collection,
    restore_active_pointer,
    restore_collection,
    snapshot_active_pointer,
    snapshot_collection,
    swap_collection,
    upsert_chunks,
    verify_staged_collection,
)
from app.utils.config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    CHROMA_COLLECTION_NAME,
    CHROMA_PERSIST_DIR,
    KNOWLEDGE_PACK_DIR,
)
from app.utils.helpers import get_logger

logger = get_logger(__name__)

INDEX_METADATA_PATH = os.path.join(CHROMA_PERSIST_DIR, "index_metadata.json")


def _write_index_metadata(
    chunks, documents_count: int, vector_count: int, generation_id: str
) -> dict:
    per_document: dict[str, dict] = {}
    for chunk in chunks:
        meta = chunk["metadata"]
        source = meta["source_document"]
        entry = per_document.setdefault(source, {"pages": set(), "chunks": 0})
        entry["pages"].add(int(meta["page_number"]))
        entry["chunks"] += 1

    payload = {
        "indexed_at": datetime.now(timezone.utc).isoformat(),
        "knowledge_pack_dir": KNOWLEDGE_PACK_DIR,
        "collection_name": CHROMA_COLLECTION_NAME,
        "generation_id": generation_id,
        "persist_directory": CHROMA_PERSIST_DIR,
        "documents_loaded": documents_count,
        "chunks_created": len(chunks),
        "vectors_indexed": vector_count,
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        **embedding_config(),
        "documents": [
            {
                "source_document": source,
                "pages": sorted(values["pages"]),
                "chunks": values["chunks"],
            }
            for source, values in sorted(per_document.items())
        ],
    }

    _write_json_atomic(INDEX_METADATA_PATH, payload)
    return payload


def _write_json_atomic(path: str, payload: dict) -> None:
    """Replace a JSON file only after the complete document is on disk."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    temporary = f"{path}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    os.replace(temporary, path)


def _read_index_bytes() -> bytes | None:
    try:
        with open(INDEX_METADATA_PATH, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def _restore_index_bytes(payload: bytes | None) -> None:
    """Restore captured index metadata with an atomic replace."""
    if payload is None:
        try:
            os.remove(INDEX_METADATA_PATH)
        except OSError:
            pass
        return
    os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)
    temporary = f"{INDEX_METADATA_PATH}.tmp"
    with open(temporary, "wb") as handle:
        handle.write(payload)
    os.replace(temporary, INDEX_METADATA_PATH)


def snapshot_index_bytes() -> bytes | None:
    """Capture index metadata so a caller can roll back a failed refresh."""
    return _read_index_bytes()


def restore_index_bytes(payload: bytes | None) -> None:
    """Public wrapper around the atomic metadata restore."""
    _restore_index_bytes(payload)


def _source_summaries(
    documents: list[dict[str, Any]], chunks: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for document in documents:
        name = str(document["source_document"])
        entry = summary.setdefault(
            name,
            {"pages": set(), "chunks": 0, "file_path": document.get("file_path", "")},
        )
        entry["pages"].add(int(document["page_number"]))
    for chunk in chunks:
        metadata = chunk["metadata"]
        entry = summary.setdefault(
            str(metadata["source_document"]),
            {"pages": set(), "chunks": 0, "file_path": metadata.get("file_path", "")},
        )
        entry["pages"].add(int(metadata["page_number"]))
        entry["chunks"] += 1
    return summary


def _upsert_policy_sources(
    documents: list[dict[str, Any]], chunks: list[dict[str, Any]]
) -> None:
    """Register each indexed PDF so retrieved evidence can link to it later."""
    summaries = _source_summaries(documents, chunks)
    if not summaries:
        return

    create_all_tables()
    with SessionLocal() as db:
        _sync_policy_sources(db, summaries)
        db.commit()


def _sync_policy_sources(
    db: Session, summaries: dict[str, dict[str, Any]]
) -> None:
    existing = {
        row.document_name: row
        for row in db.query(PolicySource).all()
    }
    now = datetime.now(timezone.utc)
    for name, info in sorted(summaries.items()):
        row = existing.get(name)
        if row is None:
            row = PolicySource(
                id=str(uuid.uuid4()),
                document_name=name,
                file_path=str(info["file_path"]),
                document_type="PDF",
                total_pages=len(info["pages"]),
                total_chunks=int(info["chunks"]),
                ingested_at=now,
                status="ACTIVE",
            )
            db.add(row)
        else:
            row.file_path = str(info["file_path"])
            row.document_type = "PDF"
            row.total_pages = len(info["pages"])
            row.total_chunks = int(info["chunks"])
            row.ingested_at = now
            row.status = "ACTIVE"

    for name, row in existing.items():
        if name not in summaries and row.status != "INACTIVE":
            row.status = "INACTIVE"


def ingest_knowledge_pack(force: bool = False) -> dict:
    """Load, chunk, embed, and index the approved knowledge pack atomically."""
    existing = collection_count()
    if existing > 0 and not force:
        logger.info("Knowledge index already populated with %d vectors", existing)
        return {
            "status": "already_indexed",
            "vector_count": existing,
            "index_metadata_path": INDEX_METADATA_PATH,
        }

    with rebuild_lock():
        previous_metadata = snapshot_index_bytes()
        previous_pointer = snapshot_active_pointer()
        staging_name: str | None = None
        published = False
        try:
            cleanup_superseded_generations()
            documents = load_documents()
            chunks = chunk_documents(documents)
            embeddings = embed_texts([chunk["content"] for chunk in chunks])

            staging_name, staging = create_staging_collection("rebuild")
            vector_count = upsert_chunks(chunks, embeddings, collection=staging)
            verify_staged_collection(staging, chunks)

            metadata = _write_index_metadata(
                chunks, len(documents), vector_count, str(staging.name)
            )
            swap_collection(staging, expected_pointer=previous_pointer)
            published = True
            staging_name = None

            _upsert_policy_sources(documents, chunks)
            logger.info(
                "Indexed %d chunks from %d PDF pages", len(chunks), len(documents)
            )
        except Exception:
            if published:
                restore_active_pointer(previous_pointer)
            restore_index_bytes(previous_metadata)
            raise
        finally:
            if staging_name:
                drop_collection(staging_name)

    return {"status": "indexed", **metadata, "index_metadata_path": INDEX_METADATA_PATH}


def clear_knowledge_index() -> dict:
    """Empty the vector index after the last knowledge PDF is removed."""
    with rebuild_lock():
        generation = reset_collection()
        metadata = _write_index_metadata([], 0, 0, str(generation.name))
    return {"status": "cleared", **metadata, "index_metadata_path": INDEX_METADATA_PATH}


if __name__ == "__main__":
    stats = ingest_knowledge_pack()
    print(json.dumps(stats, indent=2))
