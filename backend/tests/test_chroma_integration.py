"""Opt-in smoke test for the real ChromaDB dependency."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.slow


def test_real_chroma_persists_generations(tmp_path):
    """Verify the real client still supports immutable generation collections."""
    import chromadb

    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    collection = client.get_or_create_collection(
        name="fraud_knowledge__gen_test",
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )
    collection.upsert(
        ids=["chunk-a", "chunk-b"],
        documents=["Approved policy A.", "Approved policy B."],
        embeddings=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
    )

    reopened = client.get_collection(
        name="fraud_knowledge__gen_test", embedding_function=None
    )
    assert reopened.count() == 2

    client.delete_collection(name="fraud_knowledge__gen_test")
    with pytest.raises(chromadb.errors.NotFoundError):
        client.get_collection(
            name="fraud_knowledge__gen_test", embedding_function=None
        )
