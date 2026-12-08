"""Fast embedding isolation checks plus an opt-in real-model integration test."""

from __future__ import annotations

import pytest

from app.rag.embedder import embed_query, embed_texts
from app.utils.config import CHROMA_PERSIST_DIR, DATABASE_URL
from tests.conftest import STUB_EMBEDDING_DIM


def test_default_resources_are_isolated_from_live_backend():
    assert "fraud-pytest-" in DATABASE_URL.replace("\\", "/")
    assert "fraud-pytest-" in CHROMA_PERSIST_DIR.replace("\\", "/")


def test_default_embeddings_are_deterministic_and_384_dimensional():
    texts = [
        "cash deposits below the reporting threshold",
        "wire transfer to an overseas beneficiary",
    ]
    first = embed_texts(texts)
    second = embed_texts(texts)

    assert first == second
    assert len(first) == 2
    assert all(len(vector) == STUB_EMBEDDING_DIM for vector in first)
    assert first[0] != first[1]
    assert embed_query(texts[0]) == pytest.approx(first[0])


@pytest.mark.slow
def test_real_sentence_transformer_uses_expected_dimension():
    """Opt-in check that the approved local model still returns 384 dimensions."""
    from app.rag.embedder import get_embedding_model

    model = get_embedding_model()
    assert type(model).__name__ == "SentenceTransformer"
    vector = model.encode(
        "approved policy for cash deposit red flags",
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    assert len(vector) == STUB_EMBEDDING_DIM
