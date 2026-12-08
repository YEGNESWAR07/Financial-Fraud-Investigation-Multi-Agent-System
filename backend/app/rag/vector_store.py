"""
ChromaDB vector store for approved knowledge chunks.

The index is persisted under backend/chroma_db and uses cosine distance so
retrieval scores can be reported as similarity values in [0, 1]. Each rebuild
creates a new immutable generation collection and publishes it through an
active-index pointer file. Readers resolve that pointer on every call, so a
failed or interrupted rebuild never removes the previously queryable index.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

import chromadb

from app.utils.config import CHROMA_COLLECTION_NAME, CHROMA_PERSIST_DIR
from app.utils.helpers import get_logger

logger = get_logger(__name__)

_client: chromadb.PersistentClient | None = None
_client_lock = threading.Lock()
_pointer_lock = threading.RLock()

ACTIVE_INDEX_FILENAME = "active_index.json"
REBUILD_LOCK_FILENAME = "index_rebuild.lock"
COLLECTION_METADATA = {"hnsw:space": "cosine"}
GENERATION_PREFIX = f"{CHROMA_COLLECTION_NAME}__gen_"

_rebuild_state = threading.local()


class IndexRebuildInProgress(RuntimeError):
    """Raised when another process is rebuilding the knowledge index."""


class ConcurrentIndexRebuildError(RuntimeError):
    """Raised when the active pointer changed after a rebuild snapshot."""


def get_client() -> chromadb.PersistentClient:
    """Return a shared persistent ChromaDB client."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)
                _client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    return _client


def _active_index_path() -> str:
    return os.path.join(CHROMA_PERSIST_DIR, ACTIVE_INDEX_FILENAME)


def _index_metadata_path() -> str:
    return os.path.join(CHROMA_PERSIST_DIR, "index_metadata.json")


def _new_generation_id(prefix: str) -> str:
    return f"{GENERATION_PREFIX}{prefix}_{uuid.uuid4().hex[:12]}"


def _write_json_atomic(path: str, payload: dict[str, Any]) -> None:
    """Publish a complete JSON document with one atomic replace."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    temporary = f"{path}.{uuid.uuid4().hex}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.flush()
        try:
            os.fsync(handle.fileno())
        except OSError:
            logger.debug("Could not fsync %s; relying on atomic replace", temporary)
    os.replace(temporary, path)


def _read_pointer() -> dict[str, Any] | None:
    """Read the active pointer, distinguishing absence from corruption."""
    try:
        with open(_active_index_path(), "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        logger.warning("Active index pointer could not be read: %s", exc)
        raise RuntimeError("Active index pointer is invalid") from exc

    if not isinstance(payload, dict):
        raise RuntimeError("Active index pointer is invalid")
    generation_id = payload.get("generation_id")
    if not isinstance(generation_id, str) or not generation_id:
        raise RuntimeError("Active index pointer has no generation id")
    return payload


def write_generation_metadata(generation_id: str, vector_count: int) -> dict[str, Any]:
    """Record the generation about to be published in index metadata.

    This patch is written before the pointer replace, so any generation that is
    successfully published also has matching audit metadata. Existing document
    details are preserved.
    """
    path = _index_metadata_path()
    payload: dict[str, Any] = {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if isinstance(loaded, dict):
            payload = loaded
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        logger.warning("Index metadata could not be read for generation sync: %s", exc)
    payload["generation_id"] = str(generation_id)
    payload["vectors_indexed"] = int(vector_count)
    payload.setdefault("chunks_created", int(vector_count))
    _write_json_atomic(path, payload)
    return payload


def snapshot_active_pointer() -> bytes | None:
    """Capture the current pointer bytes so a failed publish can be reverted."""
    try:
        with open(_active_index_path(), "rb") as handle:
            return handle.read()
    except FileNotFoundError:
        return None


def restore_active_pointer(payload: bytes | None) -> bool:
    """Revert the active pointer without renaming or deleting a collection."""
    with _pointer_lock:
        path = _active_index_path()
        if payload is None:
            try:
                os.remove(path)
                return True
            except FileNotFoundError:
                return False
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        temporary = f"{path}.{uuid.uuid4().hex}.tmp"
        with open(temporary, "wb") as handle:
            handle.write(payload)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                logger.debug("Could not fsync %s; relying on atomic replace", temporary)
        os.replace(temporary, path)
        return True


@contextmanager
def rebuild_lock(timeout: float = 180.0, stale_seconds: float = 600.0):
    """Serialize index rebuilds across processes with a stale-safe lock file.

    Reentrant use inside the same thread is allowed so API rollback wrappers can
    call ingest_knowledge_pack() without deadlocking on their own lock.
    """
    depth = int(getattr(_rebuild_state, "depth", 0))
    if depth:
        _rebuild_state.depth = depth + 1
        try:
            yield
        finally:
            _rebuild_state.depth -= 1
        return

    path = os.path.join(CHROMA_PERSIST_DIR, REBUILD_LOCK_FILENAME)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    token = f"{os.getpid()}:{uuid.uuid4().hex}"
    deadline = time.monotonic() + timeout

    while True:
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            break
        except FileExistsError:
            try:
                age = time.time() - os.path.getmtime(path)
            except OSError:
                age = 0.0
            if age > stale_seconds:
                try:
                    os.remove(path)
                except OSError:
                    pass
                continue
            if time.monotonic() >= deadline:
                raise IndexRebuildInProgress(
                    "The knowledge index is being rebuilt. Try again shortly."
                )
            time.sleep(0.05)

    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(token)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                logger.debug("Could not fsync the rebuild lock file")
        _rebuild_state.depth = 1
        yield
    finally:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                owner = handle.read().strip()
            if owner == token:
                os.remove(path)
        except OSError:
            logger.debug("Rebuild lock was already removed")
        _rebuild_state.depth = 0


def _ensure_active_pointer() -> dict[str, Any]:
    """Resolve the pointer, adopting a legacy collection on first use."""
    with _pointer_lock:
        pointer = _read_pointer()
        if pointer is not None:
            return pointer

        client = get_client()
        known = {item.name for item in client.list_collections()}
        if CHROMA_COLLECTION_NAME in known:
            generation_id = CHROMA_COLLECTION_NAME
            vector_count = int(
                client.get_collection(
                    name=generation_id, embedding_function=None
                ).count()
            )
        else:
            generation_id = _new_generation_id("bootstrap")
            client.get_or_create_collection(
                name=generation_id,
                metadata=dict(COLLECTION_METADATA),
                embedding_function=None,
            )
            vector_count = 0

        pointer = {
            "version": 1,
            "generation_id": generation_id,
            "collection_name": CHROMA_COLLECTION_NAME,
            "vector_count": vector_count,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "previous_generation_id": None,
        }
        _write_json_atomic(_active_index_path(), pointer)
        logger.info("Active knowledge generation initialized: %s", generation_id)
        return pointer


def get_active_generation() -> dict[str, Any]:
    """Return the pointer payload that readers use to resolve the index."""
    return dict(_ensure_active_pointer())


def get_collection():
    """Resolve the active generation on every call, never a cached handle."""
    pointer = _ensure_active_pointer()
    return get_client().get_collection(
        name=str(pointer["generation_id"]), embedding_function=None
    )


def refresh_collection():
    """Reopen the client after an external index change."""
    global _client
    with _client_lock:
        _client = None
    logger.info("Refreshed the ChromaDB client")
    return get_collection()


def get_collection_and_count() -> tuple[Any, int]:
    """Return the active collection and count, recovering from stale clients."""
    try:
        collection = get_collection()
        return collection, collection.count()
    except Exception as exc:
        logger.warning("Knowledge collection handle is stale; refreshing: %s", exc)
        collection = refresh_collection()
        return collection, collection.count()


def create_staging_collection(prefix: str) -> tuple[str, Any]:
    """Create a uniquely named immutable generation collection for a rebuild."""
    name = _new_generation_id(prefix)
    collection = get_client().get_or_create_collection(
        name=name,
        metadata=dict(COLLECTION_METADATA),
        embedding_function=None,
    )
    return name, collection


def drop_collection(name: str) -> bool:
    """Delete a non-active collection, tolerating an already absent one."""
    if not name:
        return False
    with _pointer_lock:
        pointer = _read_pointer()
        protected = set()
        if pointer is not None:
            protected = {
                str(pointer.get("generation_id") or ""),
                str(pointer.get("previous_generation_id") or ""),
            }
        protected.discard("")
        if name in protected:
            logger.warning("Refusing to delete protected generation %s", name)
            return False
        try:
            get_client().delete_collection(name=name)
            return True
        except Exception as exc:
            logger.info("Collection %s was already absent: %s", name, exc)
            return False


def cleanup_superseded_generations() -> list[str]:
    """Remove old generation collections while protecting active generations."""
    with _pointer_lock:
        pointer = _read_pointer()
        if pointer is None:
            return []
        removed: list[str] = []
        for item in get_client().list_collections():
            name = str(item.name)
            if not name.startswith(GENERATION_PREFIX):
                continue
            current = _read_pointer() or pointer
            protected = {
                str(current.get("generation_id") or ""),
                str(current.get("previous_generation_id") or ""),
            }
            if name in protected:
                continue
            try:
                get_client().delete_collection(name=name)
                removed.append(name)
            except Exception as exc:
                logger.info("Could not remove superseded generation %s: %s", name, exc)
        return removed


def verify_staged_collection(collection: Any, chunks: list[dict[str, Any]]) -> None:
    """Check vector count and citation metadata before a staging publication."""
    expected = {
        str(chunk["chunk_id"]): chunk["metadata"]
        for chunk in chunks
    }
    actual_count = int(collection.count())
    if actual_count != len(expected):
        raise ValueError(
            f"Staged index count {actual_count} does not match {len(expected)} chunks"
        )
    if not expected:
        return

    fetched = collection.get(ids=list(expected), include=["metadatas"])
    ids = [str(item) for item in (fetched.get("ids") or [])]
    metadatas = fetched.get("metadatas") or []
    if len(ids) != len(expected) or set(ids) != set(expected):
        raise ValueError("Staged index is missing expected chunk ids")

    for chunk_id, metadata in zip(ids, metadatas):
        metadata = metadata or {}
        wanted = expected[chunk_id]
        source = metadata.get("source_document", metadata.get("source", ""))
        if str(source) != str(wanted.get("source_document", "")):
            raise ValueError(f"Staged metadata source mismatch for {chunk_id}")
        page = metadata.get("page_number", metadata.get("page", 0))
        if int(page or 0) != int(wanted.get("page_number", 0) or 0):
            raise ValueError(f"Staged metadata page mismatch for {chunk_id}")


def publish_active_generation(
    collection: Any,
    vector_count: int | None = None,
    expected_pointer: bytes | None = None,
) -> dict[str, Any]:
    """Publish a verified generation with one atomic pointer replace."""
    with _pointer_lock:
        if expected_pointer is not None and snapshot_active_pointer() != expected_pointer:
            raise ConcurrentIndexRebuildError(
                "The active knowledge index changed during the rebuild. Retry the request."
            )
        current = _read_pointer()
        generation_id = str(collection.name)
        if current is not None and current.get("generation_id") == generation_id:
            return dict(current)

        count = int(collection.count() if vector_count is None else vector_count)
        pointer = {
            "version": 1,
            "generation_id": generation_id,
            "collection_name": CHROMA_COLLECTION_NAME,
            "vector_count": count,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "previous_generation_id": (
                str(current["generation_id"])
                if current is not None and current.get("generation_id")
                else None
            ),
        }
        _write_json_atomic(_active_index_path(), pointer)
        logger.info(
            "Published knowledge generation %s with %d vectors",
            generation_id,
            count,
        )
        return pointer


def swap_collection(
    staging: Any, expected_pointer: bytes | None = None
) -> Any:
    """Publish a verified staging collection as the active generation.

    No collection is renamed or deleted, so readers keep using the previous
    generation until the pointer replacement has completed. When an expected
    pointer snapshot is supplied, a concurrent publication aborts this swap.
    """
    publish_active_generation(staging, expected_pointer=expected_pointer)
    return staging


def reset_collection():
    """Publish an empty generation for an explicit index clear."""
    _, generation = create_staging_collection("empty")
    write_generation_metadata(str(generation.name), 0)
    swap_collection(generation)
    return generation


def upsert_chunks(
    chunks: list[dict[str, Any]],
    embeddings: list[list[float]],
    collection: Any | None = None,
) -> int:
    """Upsert chunks and their embeddings, returning the indexed count."""
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length")

    target = collection if collection is not None else get_collection()
    target.upsert(
        ids=[chunk["chunk_id"] for chunk in chunks],
        documents=[chunk["content"] for chunk in chunks],
        metadatas=[chunk["metadata"] for chunk in chunks],
        embeddings=embeddings,
    )
    return int(target.count())


def collection_count() -> int:
    return get_collection_and_count()[1]


def snapshot_collection() -> dict[str, Any] | None:
    """Read the active index into memory so a later failure can restore it."""
    try:
        collection, count = get_collection_and_count()
        payload: dict[str, Any] = {
            "metadata": dict(collection.metadata or {}),
            "ids": [],
            "documents": [],
            "metadatas": [],
            "embeddings": [],
        }
        if count == 0:
            return payload
        data = collection.get(include=["documents", "metadatas", "embeddings"])
        ids = data.get("ids")
        documents = data.get("documents")
        metadatas = data.get("metadatas")
        embeddings = data.get("embeddings")
        payload["ids"] = list(ids) if ids is not None else []
        payload["documents"] = list(documents) if documents is not None else []
        payload["metadatas"] = list(metadatas) if metadatas is not None else []
        payload["embeddings"] = (
            [[float(value) for value in vector] for vector in embeddings]
            if embeddings is not None
            else []
        )
        if len(payload["ids"]) != count:
            logger.warning("Snapshot read %d of %d vectors", len(payload["ids"]), count)
        return payload
    except Exception as exc:
        logger.warning("Could not snapshot the knowledge index: %s", exc)
        return None


def restore_collection(snapshot: dict[str, Any] | None) -> bool:
    """Publish a new generation containing a snapshot of the active index."""
    if snapshot is None:
        return False
    name, staging = create_staging_collection("restore")
    try:
        ids = list(snapshot.get("ids") or [])
        if ids:
            staging.upsert(
                ids=ids,
                documents=list(snapshot.get("documents") or []),
                metadatas=list(snapshot.get("metadatas") or []),
                embeddings=list(snapshot.get("embeddings") or []),
            )
        if int(staging.count()) != len(ids):
            raise ValueError("Restored index count does not match the snapshot")
        write_generation_metadata(str(staging.name), len(ids))
        swap_collection(staging)
        logger.info("Restored %d vectors into the knowledge index", len(ids))
        return True
    except Exception:
        drop_collection(name)
        raise


def get_index_stats() -> dict[str, Any]:
    _, vector_count = get_collection_and_count()
    return {
        "collection_name": CHROMA_COLLECTION_NAME,
        "persist_directory": CHROMA_PERSIST_DIR,
        "vector_count": vector_count,
    }
