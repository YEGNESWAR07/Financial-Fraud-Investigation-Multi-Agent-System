"""Tests for official-source fallback, validation, and citation persistence."""

from __future__ import annotations

from app.models.models import FraudCase, RetrievedEvidence
from app.agents import policy_retrieval as policy_retrieval_module
from app.rag import external_search, rag_service as rag_service_module
from app.rag.rag_service import RAGService
from app.services.case_service import persist_state


def test_official_search_query_uses_only_generic_topic():
    query = external_search.official_search_query(
        "Structuring - customer Alice Smith account 987654"
    )

    assert query == (
        "Official regulatory guidance on cash transaction structuring and suspicious activity"
    )
    assert "Alice" not in query
    assert "987654" not in query


def test_official_url_validation_rejects_non_official_and_insecure_urls():
    assert external_search._is_allowed_official_url(
        "https://www.fincen.gov/news/news-releases"
    )
    assert not external_search._is_allowed_official_url(
        "https://fincen.gov.attacker.example/news"
    )
    assert not external_search._is_allowed_official_url(
        "http://www.fincen.gov/news"
    )
    assert not external_search._is_allowed_official_url(
        "https://user@www.fincen.gov/news"
    )


def test_tavily_results_are_filtered_and_have_citation_metadata(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "results": [
                    {
                        "title": "Official guidance",
                        "url": "https://www.fincen.gov/guidance",
                        "content": "Relevant official guidance.",
                        "score": 0.83,
                    },
                    {
                        "title": "Untrusted result",
                        "url": "https://fincen.gov.attacker.example/page",
                        "content": "Must not be retained.",
                        "score": 0.99,
                    },
                ]
            }

    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr(external_search, "TAVILY_API_KEY", "test-key")
    monkeypatch.setattr(external_search.requests, "post", fake_post)
    results = external_search.search_official_sources("official guidance")

    assert len(results) == 1
    assert results[0]["source_type"] == "EXTERNAL"
    assert results[0]["source_url"] == "https://www.fincen.gov/guidance"
    assert results[0]["score"] == 0.83
    assert results[0]["chunk_id"].startswith("web-")
    assert captured["json"]["api_key"] == "test-key"
    assert "fincen.gov" in captured["json"]["include_domains"]


def test_local_evidence_is_used_without_external_key(monkeypatch):
    local_result = {"chunk_id": "local-1", "score": 0.2}
    monkeypatch.setattr(rag_service_module, "TAVILY_API_KEY", "")
    monkeypatch.setattr(rag_service_module, "retrieve", lambda *args, **kwargs: [local_result])
    monkeypatch.setattr(
        rag_service_module,
        "search_official_sources",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected external call")),
    )

    results = RAGService().retrieve_for_case(
        alert_type="Structuring",
        case_observations="Private customer and transaction information.",
    )

    assert results == [local_result]


def test_local_evidence_is_retained_if_external_fallback_fails(monkeypatch):
    local_result = {"chunk_id": "local-1", "score": 0.2}
    monkeypatch.setattr(rag_service_module, "TAVILY_API_KEY", "test-key")
    monkeypatch.setattr(rag_service_module, "retrieve", lambda *args, **kwargs: [local_result])

    def fail_external(*args, **kwargs):
        raise external_search.ExternalSearchError("network unavailable")

    monkeypatch.setattr(rag_service_module, "search_official_sources", fail_external)

    results = RAGService().retrieve_for_case(
        alert_type="Structuring",
        case_observations="Private customer and transaction information.",
    )

    assert results == [local_result]


def test_external_fallback_query_excludes_case_observations(monkeypatch):
    captured = {}

    def fake_search(query, top_k):
        captured["query"] = query
        return [{
            "chunk_id": "web-1",
            "content": "Official source passage.",
            "source_document": "Official guidance",
            "source_type": "EXTERNAL",
            "source_url": "https://www.fincen.gov/guidance",
            "page_number": 0,
            "score": 0.8,
            "query_text": query,
        }]

    monkeypatch.setattr(rag_service_module, "TAVILY_API_KEY", "test-key")
    monkeypatch.setattr(rag_service_module, "retrieve", lambda *args, **kwargs: [])
    monkeypatch.setattr(rag_service_module, "search_official_sources", fake_search)

    results = RAGService().retrieve_for_case(
        alert_type="Structuring - Jane Doe 123456",
        case_observations="Private account 999999 and transaction 888888.",
    )

    assert results[0]["source_type"] == "EXTERNAL"
    assert "Jane Doe" not in captured["query"]
    assert "999999" not in captured["query"]
    assert captured["query"] == (
        "Official regulatory guidance on cash transaction structuring and suspicious activity"
    )


def test_empty_local_index_skips_ingestion_when_no_pdfs_exist(monkeypatch):
    monkeypatch.setattr(rag_service_module, "collection_count", lambda: 0)
    monkeypatch.setattr(rag_service_module, "load_document_names", lambda: [])
    monkeypatch.setattr(
        rag_service_module,
        "ingest_knowledge_pack",
        lambda: (_ for _ in ()).throw(AssertionError("unexpected ingestion")),
    )

    assert RAGService().ensure_indexed() == {
        "status": "no_local_documents",
        "vector_count": 0,
    }


def test_policy_node_exposes_external_source_as_clickable_citation(monkeypatch):
    monkeypatch.setattr(policy_retrieval_module.rag_service, "ensure_indexed", lambda: {})
    monkeypatch.setattr(
        policy_retrieval_module.rag_service,
        "retrieve_for_case",
        lambda **kwargs: [{
            "chunk_id": "web-1",
            "content": "Official source passage.",
            "source_document": "Official guidance",
            "source_type": "EXTERNAL",
            "source_url": "https://www.fincen.gov/guidance",
            "page_number": 0,
            "score": 0.8,
            "query_text": "Official regulatory guidance.",
        }],
    )

    result = policy_retrieval_module.policy_retrieval_node({
        "alert_data": {
            "alert_id": "alert-1",
            "alert_type": "Structuring",
            "trigger_reason": "Repeated cash deposits.",
        },
        "retrieved_evidence": [],
        "retrieval_queries": [],
        "node_executions": [],
        "routing_history": [],
    })

    assert result["retrieval_status"] == "EXTERNAL"
    assert result["node_executions"][0]["validation_result"] == "OFFICIAL_SOURCE_FALLBACK"
    assert result["citations"][0]["source_url"] == "https://www.fincen.gov/guidance"
    assert "https://www.fincen.gov/guidance" in result["citations"][0]["citation"]


def test_external_evidence_url_is_persisted_without_local_policy_link(loaded_db):
    case = loaded_db.query(FraudCase).first()
    assert case is not None
    source_url = "https://www.fincen.gov/guidance"

    persist_state(loaded_db, case, {
        "workflow_status": "RUNNING",
        "current_node": "policy_retrieval",
        "retrieved_evidence": [{
            "chunk_id": "web-external-1",
            "content": "Official source passage.",
            "source_document": "Official guidance",
            "source_type": "EXTERNAL",
            "source_url": source_url,
            "page_number": 0,
            "score": 0.8,
            "query_text": "Official regulatory guidance.",
        }],
    })

    evidence = (
        loaded_db.query(RetrievedEvidence)
        .filter(RetrievedEvidence.chunk_id == "web-external-1")
        .one()
    )
    assert evidence.source_type == "EXTERNAL"
    assert evidence.source_url == source_url
    assert evidence.policy_source_id is None
