"""Tests for PDF loading, chunking, embedding, indexing, and top-3 retrieval."""

from __future__ import annotations

import json
import os
import threading
import time

import pytest

import app.rag.ingest as ingest_module
import app.rag.vector_store as vector_store
from app.models.models import FraudCase, PolicySource, RetrievedEvidence
from app.rag import retriever
from app.rag.chunker import chunk_documents
from app.rag.ingest import INDEX_METADATA_PATH, ingest_knowledge_pack
from app.rag.loader import load_documents
from app.rag.rag_service import RAGService
from app.rag.retriever import RetrievalError, retrieve
from app.rag.vector_store import (
    ConcurrentIndexRebuildError,
    IndexRebuildInProgress,
    collection_count,
    rebuild_lock,
    restore_collection,
    snapshot_collection,
)
from app.services.case_service import persist_state
from app.utils.config import CHUNK_SIZE, TOP_K_RETRIEVAL

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def knowledge_index():
    stats = ingest_knowledge_pack(force=True)
    assert stats["status"] == "indexed"
    assert stats["vectors_indexed"] > 0
    return stats


def test_pdf_loading_extracts_documents():
    documents = load_documents()
    sources = {doc["source_document"] for doc in documents}

    assert len(sources) > 0
    assert len(documents) >= len(sources)
    assert all(doc["text"].strip() for doc in documents)
    assert all(doc["page_number"] >= 1 for doc in documents)


def test_chunking_preserves_citations():
    documents = load_documents()
    chunks = chunk_documents(documents)

    assert len(chunks) > len(documents)
    assert all(len(chunk["content"]) <= CHUNK_SIZE + 100 for chunk in chunks)
    for chunk in chunks:
        metadata = chunk["metadata"]
        assert metadata["chunk_id"]
        assert metadata["source_document"]
        assert metadata["page_number"] >= 1


def test_ingestion_populates_chromadb(knowledge_index):
    assert knowledge_index["chunks_created"] == knowledge_index["vectors_indexed"]
    assert knowledge_index["collection_name"]
    assert collection_count() == knowledge_index["vectors_indexed"]

    with open(INDEX_METADATA_PATH, "r", encoding="utf-8") as handle:
        metadata = json.load(handle)
    assert metadata["vectors_indexed"] == metadata["chunks_created"]
    assert sum(doc["chunks"] for doc in metadata["documents"]) == metadata["chunks_created"]
    assert all(doc["pages"] and doc["source_document"] for doc in metadata["documents"])


def test_policy_sources_are_registered_during_ingestion(knowledge_index, loaded_db):
    expected_sources = {doc["source_document"] for doc in load_documents()}
    rows = loaded_db.query(PolicySource).all()
    registered = {row.document_name for row in rows}

    assert expected_sources <= registered
    for row in rows:
        if row.document_name in expected_sources:
            assert row.status == "ACTIVE"
            assert row.total_pages and row.total_pages > 0
            assert row.total_chunks and row.total_chunks > 0
            assert row.file_path.endswith(row.document_name)


def test_persist_state_links_evidence_to_policy_source(knowledge_index, loaded_db):
    source_name = sorted({doc["source_document"] for doc in load_documents()})[0]
    policy_source = (
        loaded_db.query(PolicySource)
        .filter(PolicySource.document_name == source_name)
        .first()
    )
    assert policy_source is not None
    case = loaded_db.query(FraudCase).first()
    assert case is not None

    state = {
        "workflow_status": "RUNNING",
        "current_node": "policy_retrieval",
        "retrieved_evidence": [{
            "chunk_id": "test-chunk-link",
            "content": "Approved policy passage.",
            "source_document": source_name,
            "page_number": 1,
            "score": 0.9,
            "query_text": "policy query",
        }],
    }
    persist_state(loaded_db, case, state)

    evidence = (
        loaded_db.query(RetrievedEvidence)
        .filter(
            RetrievedEvidence.case_id == case.id,
            RetrievedEvidence.chunk_id == "test-chunk-link",
        )
        .one()
    )
    assert evidence.policy_source_id == policy_source.id
    assert evidence.policy_source.document_name == source_name


def test_top3_retrieval_returns_citations(knowledge_index):
    results = retrieve(
        "What are the red flags for repeated cash deposits just below a reporting threshold?"
    )

    assert len(results) == TOP_K_RETRIEVAL
    for result in results:
        assert result["content"].strip()
        assert result["source_document"].endswith(".pdf")
        assert result["page_number"] >= 1
        assert 0.0 <= result["score"] <= 1.0
        assert result["chunk_id"]


def test_rag_service_case_query(knowledge_index):
    service = RAGService()
    results = service.retrieve_for_case(
        alert_type="Structuring",
        case_observations=(
            "Fourteen cash deposits below the reporting threshold across four branches "
            "over a twenty-one-day period."
        ),
        task="pattern_analysis",
    )

    assert len(results) == TOP_K_RETRIEVAL
    citation = service.format_citation(results[0])
    assert ".pdf" in citation and "p." in citation
    assert "chunk" in citation
    assert service.build_context_block(results)


def test_empty_query_is_rejected(knowledge_index):
    with pytest.raises(ValueError):
        retrieve("   ")


def test_retrieval_failure_raises_controlled_error(monkeypatch, knowledge_index):
    def fail():
        raise RuntimeError("vector store unavailable")

    monkeypatch.setattr(retriever, "get_collection_and_count", fail)
    with pytest.raises(RetrievalError):
        retrieve("structuring red flags")


def test_snapshot_restore_preserves_queryable_index(knowledge_index):
    before_count = collection_count()
    before_ids = [
        item["chunk_id"]
        for item in retrieve("approved policy for cash deposit red flags")
    ]
    snapshot = snapshot_collection()
    assert snapshot is not None
    assert len(snapshot["ids"]) == before_count

    assert restore_collection(snapshot) is True
    assert collection_count() == before_count
    after_ids = [
        item["chunk_id"]
        for item in retrieve("approved policy for cash deposit red flags")
    ]
    assert after_ids == before_ids


def test_restore_syncs_metadata_generation(temp_generation_index):
    _seed_generation(["old-1", "old-2"])
    metadata_path = os.path.join(temp_generation_index, "index_metadata.json")
    vector_store.write_generation_metadata("stale-generation", 2)

    snapshot = snapshot_collection()
    assert snapshot is not None
    assert restore_collection(snapshot) is True

    with open(metadata_path, "r", encoding="utf-8") as handle:
        metadata = json.load(handle)
    active = vector_store.get_active_generation()
    assert metadata["generation_id"] == active["generation_id"]
    assert metadata["vectors_indexed"] == active["vector_count"] == 2


def test_failed_rebuild_preserves_previous_index(monkeypatch, knowledge_index):
    before_count = collection_count()
    before_results = retrieve("approved policy for cash deposit red flags")
    assert before_results
    before_ids = [item["chunk_id"] for item in before_results]

    def fail_upsert(*args, **kwargs):
        raise RuntimeError("simulated embedding upsert failure")

    monkeypatch.setattr(ingest_module, "upsert_chunks", fail_upsert)

    with pytest.raises(RuntimeError, match="simulated embedding upsert failure"):
        ingest_knowledge_pack(force=True)

    assert collection_count() == before_count
    after_results = retrieve("approved policy for cash deposit red flags")
    assert [item["chunk_id"] for item in after_results] == before_ids
    assert all(item["source_document"] for item in after_results)


@pytest.fixture
def temp_generation_index(monkeypatch, tmp_path):
    """Use an isolated Chroma directory instead of the committed index."""
    persist_dir = str(tmp_path / "chroma_db")
    os.makedirs(persist_dir, exist_ok=True)
    metadata_path = os.path.join(persist_dir, "index_metadata.json")
    with monkeypatch.context() as patch:
        patch.setattr(vector_store, "CHROMA_PERSIST_DIR", persist_dir)
        patch.setattr(ingest_module, "CHROMA_PERSIST_DIR", persist_dir)
        patch.setattr(ingest_module, "INDEX_METADATA_PATH", metadata_path)
        vector_store.refresh_collection()
        try:
            yield persist_dir
        finally:
            vector_store.refresh_collection()
    vector_store.refresh_collection()


def _test_chunk(chunk_id: str) -> dict:
    return {
        "chunk_id": chunk_id,
        "content": f"Approved policy statement {chunk_id}.",
        "metadata": {
            "chunk_id": chunk_id,
            "source_document": "test-policy.pdf",
            "source": "test-policy.pdf",
            "file_path": os.path.join("knowledge_pack", "test-policy.pdf"),
            "page_number": 1,
            "page": 1,
        },
    }


def _test_document() -> dict:
    return {
        "source_document": "test-policy.pdf",
        "source": "test-policy.pdf",
        "file_path": os.path.join("knowledge_pack", "test-policy.pdf"),
        "page_number": 1,
        "page": 1,
        "text": "Approved policy statement for pointer tests.",
    }


def _seed_generation(chunk_ids: list[str]) -> tuple[str, list[dict]]:
    chunks = [_test_chunk(chunk_id) for chunk_id in chunk_ids]
    embeddings = [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
        [0.5, 0.5, 0.0],
    ]
    name, collection = vector_store.create_staging_collection("seed")
    vector_store.upsert_chunks(chunks, embeddings[: len(chunks)], collection=collection)
    vector_store.verify_staged_collection(collection, chunks)
    vector_store.swap_collection(collection)
    return name, chunks


def test_failed_staged_build_keeps_previous_generation_active(
    temp_generation_index, monkeypatch
):
    old_name, _ = _seed_generation(["old-1", "old-2"])
    pointer_before = vector_store.snapshot_active_pointer()
    active_before = vector_store.get_collection()
    ids_before = set(active_before.get(include=[])["ids"])

    monkeypatch.setattr(ingest_module, "load_documents", lambda: [_test_document()])
    monkeypatch.setattr(
        ingest_module,
        "chunk_documents",
        lambda documents: [_test_chunk("new-1"), _test_chunk("new-2")],
    )
    monkeypatch.setattr(
        ingest_module,
        "embed_texts",
        lambda texts: [[1.0, 0.0, 0.0] for _ in texts],
    )

    def crash_before_publish(staging, **kwargs):
        raise RuntimeError("crash before pointer publish")

    monkeypatch.setattr(ingest_module, "swap_collection", crash_before_publish)

    with pytest.raises(RuntimeError, match="crash before pointer publish"):
        ingest_module.ingest_knowledge_pack(force=True)

    assert vector_store.snapshot_active_pointer() == pointer_before
    assert vector_store.get_active_generation()["generation_id"] == old_name
    active_after, count_after = vector_store.get_collection_and_count()
    assert count_after == len(ids_before)
    assert set(active_after.get(include=[])["ids"]) == ids_before


def test_concurrent_reader_never_queries_partial_generation(temp_generation_index):
    old_name, _ = _seed_generation(["old-1", "old-2"])
    new_chunks = [
        _test_chunk("new-1"),
        _test_chunk("new-2"),
        _test_chunk("new-3"),
    ]
    staging_name, staging = vector_store.create_staging_collection("rebuild")
    vector_store.upsert_chunks(
        new_chunks[:1], [[1.0, 0.0, 0.0]], collection=staging
    )

    seen: list[tuple[str, int]] = []
    first_read = threading.Event()
    stop = threading.Event()

    def read_active_collection():
        while not stop.is_set():
            collection, count = vector_store.get_collection_and_count()
            seen.append((collection.name, count))
            first_read.set()
            time.sleep(0.001)

    reader = threading.Thread(target=read_active_collection)
    reader.start()
    try:
        assert first_read.wait(timeout=5)
        time.sleep(0.02)
        assert seen
        assert all(name == old_name for name, _ in seen)

        vector_store.upsert_chunks(
            new_chunks[1:],
            [[0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
            collection=staging,
        )
        vector_store.verify_staged_collection(staging, new_chunks)
        vector_store.swap_collection(staging)
        time.sleep(0.02)
    finally:
        stop.set()
        reader.join(timeout=5)

    assert seen
    assert all(name in {old_name, staging_name} for name, _ in seen)
    assert vector_store.get_active_generation()["generation_id"] == staging_name
    assert vector_store.collection_count() == len(new_chunks)


def test_restart_resolves_active_generation_from_pointer(temp_generation_index):
    old_name, _ = _seed_generation(["old-1", "old-2"])
    chunks = [_test_chunk("new-1"), _test_chunk("new-2"), _test_chunk("new-3")]
    _, staging = vector_store.create_staging_collection("rebuild")
    vector_store.upsert_chunks(
        chunks,
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        collection=staging,
    )
    vector_store.verify_staged_collection(staging, chunks)
    vector_store.swap_collection(staging)

    pointer_path = os.path.join(temp_generation_index, "active_index.json")
    with open(pointer_path, "r", encoding="utf-8") as handle:
        pointer = json.load(handle)
    active_name = pointer["generation_id"]

    vector_store.refresh_collection()
    assert vector_store.get_active_generation()["generation_id"] == active_name
    restarted, count = vector_store.get_collection_and_count()
    assert restarted.name == active_name
    assert count == len(chunks)

    previous = vector_store.get_client().get_collection(
        name=old_name, embedding_function=None
    )
    assert previous.count() == 2


def test_rebuild_lock_serializes_index_updates(temp_generation_index):
    errors: list[str] = []

    def contend():
        try:
            with rebuild_lock(timeout=0.1):
                errors.append("acquired")
        except IndexRebuildInProgress as exc:
            errors.append(str(exc))

    with rebuild_lock():
        worker = threading.Thread(target=contend)
        worker.start()
        worker.join(timeout=5)

    assert not worker.is_alive()
    assert errors and "being rebuilt" in errors[0]
    assert not os.path.exists(
        os.path.join(temp_generation_index, vector_store.REBUILD_LOCK_FILENAME)
    )
    with rebuild_lock(timeout=0.1):
        pass


def test_pointer_cas_rejects_stale_publication(temp_generation_index):
    _seed_generation(["old-1", "old-2"])
    stale_pointer = vector_store.snapshot_active_pointer()

    _, concurrent = vector_store.create_staging_collection("concurrent")
    vector_store.upsert_chunks(
        [_test_chunk("concurrent-1")], [[1.0, 0.0, 0.0]], collection=concurrent
    )
    vector_store.verify_staged_collection(concurrent, [_test_chunk("concurrent-1")])
    vector_store.swap_collection(concurrent)
    concurrent_name = str(concurrent.name)

    _, stale = vector_store.create_staging_collection("stale")
    vector_store.upsert_chunks(
        [_test_chunk("stale-1")], [[0.0, 1.0, 0.0]], collection=stale
    )

    with pytest.raises(ConcurrentIndexRebuildError):
        vector_store.swap_collection(stale, expected_pointer=stale_pointer)

    assert vector_store.get_active_generation()["generation_id"] == concurrent_name
    assert set(vector_store.get_collection().get(include=[])["ids"]) == {"concurrent-1"}


def test_ingest_does_not_clobber_concurrent_publication(
    temp_generation_index, monkeypatch
):
    old_name, _ = _seed_generation(["old-1", "old-2"])
    concurrent_name, concurrent = vector_store.create_staging_collection("concurrent")
    vector_store.upsert_chunks(
        [_test_chunk("concurrent-1")], [[1.0, 0.0, 0.0]], collection=concurrent
    )
    vector_store.verify_staged_collection(concurrent, [_test_chunk("concurrent-1")])

    observed: list[bytes | None] = []
    real_snapshot = ingest_module.snapshot_active_pointer

    def snapshot_then_publish():
        before = real_snapshot()
        vector_store.swap_collection(concurrent)
        observed.append(vector_store.snapshot_active_pointer())
        return before

    monkeypatch.setattr(ingest_module, "snapshot_active_pointer", snapshot_then_publish)
    monkeypatch.setattr(ingest_module, "load_documents", lambda: [_test_document()])
    monkeypatch.setattr(
        ingest_module,
        "chunk_documents",
        lambda documents: [_test_chunk("rebuild-1")],
    )
    monkeypatch.setattr(ingest_module, "embed_texts", lambda texts: [[0.0, 1.0, 0.0]])

    with pytest.raises(ConcurrentIndexRebuildError):
        ingest_module.ingest_knowledge_pack(force=True)

    assert observed and observed[0] is not None
    assert vector_store.snapshot_active_pointer() == observed[0]
    assert vector_store.get_active_generation()["generation_id"] == concurrent_name
    assert vector_store.get_active_generation()["previous_generation_id"] == old_name

