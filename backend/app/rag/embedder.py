"""
Local sentence-transformer embeddings.

Only the approved local model is used. No API keys or external services.
"""

from __future__ import annotations

import threading
from typing import Any

from sentence_transformers import SentenceTransformer

from app.utils.config import EMBEDDING_MODEL
from app.utils.helpers import get_logger

logger = get_logger(__name__)

_model: SentenceTransformer | None = None
_model_lock = threading.Lock()


def get_embedding_model() -> SentenceTransformer:
    """Lazily load and cache the single approved embedding model (thread-safe)."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                logger.info("Loading embedding model: %s", EMBEDDING_MODEL)
                _model = SentenceTransformer(EMBEDDING_MODEL)
                logger.info("Embedding model ready: %s", EMBEDDING_MODEL)
    return _model


def warm_embedding_model() -> None:
    """Preload the model off the request path so the first search is fast."""
    try:
        get_embedding_model()
    except Exception:
        logger.exception("Could not preload the embedding model")


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of documents as normalized vectors."""
    if not texts:
        return []
    vectors = get_embedding_model().encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    return [vector.tolist() for vector in vectors]


def embed_query(text: str) -> list[float]:
    """Embed a single retrieval query as a normalized vector."""
    vector = get_embedding_model().encode(
        text,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    return vector.tolist()


def embedding_config() -> dict[str, Any]:
    return {"embedding_model": EMBEDDING_MODEL, "normalized": True}
