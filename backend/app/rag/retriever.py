"""
Top-3 similarity retrieval over the approved knowledge index.

Every result returns content, source document, page number, chunk id, and a
normalized similarity score. Retrieval failures raise RetrievalError so the
LangGraph Policy Retrieval node can route to manual review. Readers resolve
the active generation on every call through get_collection_and_count().
"""

from __future__ import annotations

from typing import Any

from app.rag.embedder import embed_query
from app.rag.vector_store import get_collection_and_count
from app.utils.config import TOP_K_RETRIEVAL
from app.utils.helpers import get_logger

logger = get_logger(__name__)


class RetrievalError(RuntimeError):
    """Raised when the vector index cannot serve a retrieval request."""


def retrieve(query: str, top_k: int = TOP_K_RETRIEVAL) -> list[dict[str, Any]]:
    """Retrieve the most relevant approved chunks for a query."""
    if not query or not query.strip():
        raise ValueError("Retrieval query must not be empty")

    try:
        collection, available = get_collection_and_count()
        if available == 0:
            logger.warning("Retrieval requested before knowledge index was populated")
            return []

        embedding = embed_query(query)
        result = collection.query(
            query_embeddings=[embedding],
            n_results=min(max(1, top_k), available),
            include=["documents", "metadatas", "distances"],
        )
    except Exception as exc:
        logger.exception("Knowledge retrieval failed")
        raise RetrievalError("Knowledge retrieval is temporarily unavailable.") from exc

    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    ids = (result.get("ids") or [[]])[0]

    results: list[dict[str, Any]] = []
    for content, metadata, distance, chunk_id in zip(documents, metadatas, distances, ids):
        metadata = metadata or {}
        try:
            score = round(max(0.0, min(1.0, 1.0 - float(distance))), 4)
        except (TypeError, ValueError):
            score = 0.0
        page = metadata.get("page_number", metadata.get("page", 0))
        source = metadata.get("source_document", metadata.get("source", "unknown"))
        results.append({
            "chunk_id": chunk_id or metadata.get("chunk_id", ""),
            "content": content,
            "source_document": source,
            "source": source,
            "page_number": int(page or 0),
            "page": int(page or 0),
            "score": score,
            "query_text": query,
        })
    return results


def retrieve_top3(query: str) -> list[dict[str, Any]]:
    """Convenience wrapper enforcing the top-3 retrieval requirement."""
    return retrieve(query, top_k=3)
