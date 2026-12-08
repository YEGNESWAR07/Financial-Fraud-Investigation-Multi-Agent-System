"""API integration tests using FastAPI TestClient."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import requests

from app.models.models import FraudCase, NodeExecution
from app.rag.rag_service import RAGService
from app.utils import config
from app.utils.helpers import safe_error_message

pytestmark = pytest.mark.integration


@pytest.fixture
def client(shared_client, loaded_db):
    return shared_client


def test_health_and_node_order(client):
    assert client.get("/health").json()["status"] == "healthy"
    nodes = client.get("/api/nodes").json()["nodes"]
    assert nodes == [
        "alert_intake",
        "entity_resolution",
        "policy_retrieval",
        "transaction_analysis",
        "pattern_analysis",
        "verifier",
        "evidence_summary",
        "analyst_review",
        "narrative",
    ]


def test_llm_status_endpoint(client, monkeypatch):
    """The diagnostic route reports the configured model without calling it."""

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "models": [
                    {"name": "qwen2.5:7b"},
                    {"name": "gemma:latest"},
                    {"name": "llama2:latest"},
                ]
            }

    monkeypatch.setattr("app.api.system.requests.get", lambda *args, **kwargs: FakeResponse())
    data = client.get("/api/system/llm-status").json()
    assert data["status"] == "ready"
    assert data["model"] == "qwen2.5:7b"
    assert data["ollama_reachable"] is True
    assert data["model_installed"] is True
    assert data["probe_requested"] is False
    # Only the configured model is exposed; unrelated installed models are hidden.
    assert data["available_models"] == ["qwen2.5:7b"]
    assert "probe=true" not in data["message"]


def test_llm_status_hides_raw_connection_details(client, monkeypatch):
    """Diagnostics stay actionable without leaking HTTP/traceback internals."""

    def fail(*args, **kwargs):
        raise requests.exceptions.ConnectionError(
            "HTTPConnectionPool(host='localhost', port=11434): Max retries exceeded "
            "(Caused by WinError 10061)"
        )

    monkeypatch.setattr("app.api.system.requests.get", fail)
    data = client.get("/api/system/llm-status").json()
    assert data["status"] == "offline"
    assert data["ollama_reachable"] is False
    assert data["error"]
    assert "HTTPConnectionPool" not in data["error"]
    assert "WinError" not in data["error"]


def test_safe_error_message_discards_technical_text():
    """Sanitization is shared by persisted errors and API responses."""
    assert safe_error_message(
        "entity_resolution model output failed validation: Unterminated string "
        "starting at: line 11 column 23 (char 506)"
    ) is None
    assert safe_error_message(RuntimeError("HTTPConnectionPool ... WinError 10061")) is None
    assert safe_error_message("Knowledge index is empty.") == "Knowledge index is empty."


def test_openai_compatible_model_list(client):
    """Tooling that probes /v1/models gets the configured model, not a 404."""
    data = client.get("/v1/models").json()
    assert data["object"] == "list"
    assert [item["id"] for item in data["data"]] == ["qwen2.5:7b"]


def test_knowledge_status_does_not_trigger_ingestion(client, monkeypatch):
    """Status must stay fast: it must never start embedding on a cold index."""

    def forbidden(*args, **kwargs):
        raise AssertionError("status endpoint called ensure_indexed()")

    monkeypatch.setattr(RAGService, "ensure_indexed", forbidden)
    response = client.get("/api/knowledge/status")
    assert response.status_code == 200
    assert response.json()["vector_count"] == 108
    assert response.json()["status"] == "ready"


def test_similar_cases_uses_local_embeddings(client, loaded_db, monkeypatch):
    """Case similarity stays local, cached by revision, and excludes the target."""
    from app.services.similarity_service import clear_embedding_cache

    target = (
        loaded_db.query(FraudCase)
        .order_by(FraudCase.case_number)
        .first()
        .case_number
    )
    calls = []
    clear_embedding_cache()

    def fake_embed(texts):
        calls.append(list(texts))
        return [
            [1.0 if "wire" in text.lower() else 0.25, 1.0 if "cash" in text.lower() else 0.5]
            for text in texts
        ]

    monkeypatch.setattr("app.services.similarity_service.embed_texts", fake_embed)
    response = client.get(f"/api/cases/{target}/similar")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    assert all(item["case_number"] != target for item in data)
    assert all(0 <= item["score"] <= 1 for item in data)
    assert isinstance(data[0]["shared_signals"], list)
    assert len(calls) == 1

    cached = client.get(f"/api/cases/{target}/similar")
    assert cached.status_code == 200
    assert cached.json() == data
    assert len(calls) == 1

    case = (
        loaded_db.query(FraudCase).filter(FraudCase.case_number == target).one()
    )
    case.updated_at = datetime.now(timezone.utc)
    loaded_db.commit()
    client.get(f"/api/cases/{target}/similar")
    assert len(calls) == 2


def test_knowledge_search_returns_results(client):
    response = client.post(
        "/api/knowledge/search",
        json={"query": "verification standards for suspicious transfers", "top_k": 3},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) <= 3
    assert data["results"][0]["source_document"]


def test_knowledge_search_rejects_empty_index_without_ingesting(client, monkeypatch):
    """Search must fail fast with a clear message instead of embedding 108 chunks."""
    monkeypatch.setattr(
        "app.api.knowledge.get_index_stats", lambda: {"vector_count": 0}
    )

    def forbidden(*args, **kwargs):
        raise AssertionError("search endpoint triggered ingestion")

    monkeypatch.setattr(RAGService, "ensure_indexed", forbidden)
    response = client.post(
        "/api/knowledge/search", json={"query": "wire transfer red flags"}
    )
    assert response.status_code == 503
    assert "index is empty" in response.json()["detail"]


def test_knowledge_search_hides_raw_retrieval_errors(client, monkeypatch):
    monkeypatch.setattr(
        "app.api.knowledge.get_index_stats", lambda: {"vector_count": 108}
    )

    def fail(*args, **kwargs):
        raise RuntimeError("sqlite3.OperationalError: no such table at 0xABCDEF")

    monkeypatch.setattr(RAGService, "retrieve", fail)
    response = client.post(
        "/api/knowledge/search", json={"query": "wire transfer red flags"}
    )
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "sqlite3" not in detail
    assert "0x" not in detail
    assert "Retry in a moment" in detail


def test_knowledge_ingest_hides_raw_errors(client, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("ChromaDB traceback: Failed to open index")

    monkeypatch.setattr("app.api.knowledge.ingest_knowledge_pack", fail)
    response = client.post("/api/knowledge/ingest")
    assert response.status_code == 500
    detail = response.json()["detail"]
    assert "ChromaDB" not in detail
    assert "traceback" not in detail
    assert "bundled PDFs" in detail


def test_dashboard_and_data_stats(client):
    stats = client.get("/api/dashboard/stats").json()
    assert stats["total_cases"] == 5
    assert stats["alert_count"] == 5

    data = client.get("/api/data/stats").json()
    assert data["cases"] == 5
    assert data["customers"] == 50
    assert data["transactions"] == 406
    assert data["alerts"] == 5


def test_case_list_and_detail(client):
    cases = client.get("/api/cases").json()
    assert len(cases) == 5
    assert [case["case_number"] for case in cases] == [
        "CASE-001",
        "CASE-002",
        "CASE-003",
        "CASE-004",
        "CASE-005",
    ]

    detail = client.get("/api/cases/CASE-001").json()
    assert detail["case_number"] == "CASE-001"
    assert len(detail["alerts"]) == 1
    assert len(detail["customers"]) == 10
    assert len(detail["transactions"]) == 75


def test_case_derived_resources(client):
    assert isinstance(client.get("/api/cases/CASE-001/state").json(), dict)
    assert isinstance(client.get("/api/cases/CASE-001/findings").json(), list)
    assert isinstance(client.get("/api/cases/CASE-001/evidence").json(), list)
    assert isinstance(client.get("/api/cases/CASE-001/executions").json(), list)


def test_case_execution_errors_are_sanitized(client, loaded_db):
    case = loaded_db.query(FraudCase).filter_by(case_number="CASE-003").first()
    execution = NodeExecution(
        id=str(uuid.uuid4()),
        case_id=case.id,
        node_name="entity_resolution",
        status="FAILED",
        started_at=datetime.now(timezone.utc),
        validation_result="MODEL_FAILURE",
        error_message=(
            "entity_resolution model output failed validation: Unterminated string "
            "starting at: line 11 column 23 (char 506)"
        ),
    )
    loaded_db.add(execution)
    loaded_db.commit()
    try:
        detail = client.get("/api/cases/CASE-003").json()
        errors = [item["error_message"] for item in detail["node_executions"]]
        assert all("Unterminated string" not in (error or "") for error in errors)
        assert all("char 506" not in (error or "") for error in errors)

        executions = client.get("/api/cases/CASE-003/executions").json()
        assert all("Unterminated string" not in (item["error_message"] or "") for item in executions)
    finally:
        loaded_db.delete(execution)
        loaded_db.commit()


def test_missing_case_returns_404(client):
    assert client.get("/api/cases/DOES-NOT-EXIST").status_code == 404
    assert (
        client.get("/api/cases/DOES-NOT-EXIST/narrative").status_code == 404
    )


def test_knowledge_endpoints(client):
    status = client.get("/api/knowledge/status").json()
    assert status["vector_count"] > 0
    assert len(status["documents"]) == 3

    results = client.post(
        "/api/knowledge/search",
        json={"query": "wire transfer red flags rapid movement", "top_k": 3},
    ).json()["results"]
    assert len(results) == 3
    assert all(result["source_document"].endswith(".pdf") for result in results)
    assert all(result["page_number"] >= 1 for result in results)


def test_full_workflow_via_api(client, mock_llm):
    case_id = "CASE-002"
    assert client.post(f"/api/workflow/cases/{case_id}/reset").status_code == 200

    start_response = client.post(f"/api/workflow/cases/{case_id}/start")
    assert start_response.status_code == 202
    started = start_response.json()
    assert started["status"] == "RUNNING"
    assert started["thread_id"] == "thread-CASE-002"
    assert started["review_payload"] is None

    status = client.get(f"/api/workflow/cases/{case_id}/status").json()
    assert status["status"] == "AWAITING_REVIEW"
    assert status["review_payload"]["allowed_decisions"] == [
        "APPROVE",
        "REJECT",
        "REQUEST_MORE_EVIDENCE",
    ]
    assert "analyst_review" not in status["completed_nodes"]

    decision_response = client.post(
        f"/api/workflow/cases/{case_id}/decision",
        json={
            "decision": "APPROVE",
            "rationale": "Evidence review supports proceeding to disposition.",
            "analyst_id": "analyst_01",
        },
    )
    assert decision_response.status_code == 200
    decision = decision_response.json()
    assert decision["status"] == "COMPLETED"
    assert decision["state"]["final_report"]["narrative_text"]

    narrative = client.get(f"/api/cases/{case_id}/narrative").json()
    assert narrative["narrative_text"]
    assert "APPROVE" in narrative["analyst_decision_summary"]

    detail = client.get(f"/api/cases/{case_id}").json()
    assert detail["case_narrative"]["narrative_text"] == narrative["narrative_text"]
    assert detail["analyst_decisions"][0]["decision"] == "APPROVE"

    decisions = client.get(f"/api/workflow/cases/{case_id}/decisions").json()
    assert len(decisions) == 1
    assert decisions[0]["decision"] == "APPROVE"

    findings = client.get(f"/api/cases/{case_id}/findings").json()
    assert len(findings) >= 2
    assert {f["agent_name"] for f in findings} == {
        "transaction_analysis",
        "pattern_analysis",
    }
    assert all(item["evidence_refs"] for item in findings)


def test_decision_validation(client, mock_llm):
    case_id = "CASE-003"
    client.post(f"/api/workflow/cases/{case_id}/reset")
    client.post(f"/api/workflow/cases/{case_id}/start")

    bad = client.post(
        f"/api/workflow/cases/{case_id}/decision",
        json={"decision": "APPROVE", "rationale": "short"},
    )
    assert bad.status_code == 422

    conflict = client.post(
        "/api/workflow/cases/CASE-004/decision",
        json={"decision": "APPROVE", "rationale": "A sufficiently detailed rationale."},
    )
    assert conflict.status_code == 409


@pytest.mark.parametrize("mode", ["hybrid", "full"])
def test_model_modes_use_background_for_approve(monkeypatch, mode):
    from app.api.workflow import _decision_uses_background

    monkeypatch.setattr(config, "LLM_MODE", mode)
    assert _decision_uses_background("APPROVE") is True
    assert _decision_uses_background("REQUEST_MORE_EVIDENCE") is True

    monkeypatch.setattr(config, "LLM_MODE", "deterministic")
    assert _decision_uses_background("APPROVE") is False
    assert _decision_uses_background("REQUEST_MORE_EVIDENCE") is True


def test_hybrid_decision_is_backgrounded_with_202(client, monkeypatch, mock_llm):
    """Model-capable modes acknowledge immediately instead of waiting on generation."""
    monkeypatch.setattr(config, "LLM_MODE", "hybrid")

    def forbidden_sync_call(*args, **kwargs):
        raise AssertionError("decision was invoked on the request path")

    monkeypatch.setattr("app.api.workflow.submit_decision", forbidden_sync_call)

    case_id = "CASE-002"
    assert client.post(f"/api/workflow/cases/{case_id}/reset").status_code == 200
    assert client.post(f"/api/workflow/cases/{case_id}/start").status_code == 202
    assert (
        client.get(f"/api/workflow/cases/{case_id}/status").json()["status"]
        == "AWAITING_REVIEW"
    )

    response = client.post(
        f"/api/workflow/cases/{case_id}/decision",
        json={
            "decision": "APPROVE",
            "rationale": "Evidence review supports proceeding to disposition.",
            "analyst_id": "analyst_01",
        },
    )
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "RUNNING"
    assert data["workflow_status"] == "RUNNING"
    assert data["current_node"] == "narrative"
    assert data["review_payload"] is None
    assert data["resumed"] is True
    assert "poll the status endpoint" in data["message"]

    status = client.get(f"/api/workflow/cases/{case_id}/status").json()
    assert status["status"] == "COMPLETED"
    assert status["has_final_report"] is True
    narrative_response = client.get(f"/api/cases/{case_id}/narrative")
    assert "narrative_text" in narrative_response.json(), narrative_response.json()


def test_more_evidence_decision_is_backgrounded_even_in_deterministic_mode(
    client, monkeypatch, mock_llm
):
    """Re-review replays retrieval/review, so it never blocks the response."""
    monkeypatch.setattr(config, "LLM_MODE", "deterministic")

    case_id = "CASE-003"
    assert client.post(f"/api/workflow/cases/{case_id}/reset").status_code == 200
    assert client.post(f"/api/workflow/cases/{case_id}/start").status_code == 202

    response = client.post(
        f"/api/workflow/cases/{case_id}/decision",
        json={
            "decision": "REQUEST_MORE_EVIDENCE",
            "rationale": "Custody chain needs corroboration before disposition.",
            "analyst_id": "analyst_02",
        },
    )
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "RUNNING"
    assert data["current_node"] == "policy_retrieval"
    assert data["review_payload"] is None
    assert "Re-review is running" in data["message"]

    status = client.get(f"/api/workflow/cases/{case_id}/status").json()
    assert status["status"] == "AWAITING_REVIEW"
    assert status["review_payload"]["allowed_decisions"] == [
        "APPROVE",
        "REJECT",
        "REQUEST_MORE_EVIDENCE",
    ]
    decisions = client.get(f"/api/workflow/cases/{case_id}/decisions").json()
    assert len(decisions) == 1
    assert decisions[0]["decision"] == "REQUEST_MORE_EVIDENCE"


def test_async_decision_validates_review_gate_before_scheduling(client, monkeypatch):
    """A 202 is never issued for a case that cannot accept a decision."""
    monkeypatch.setattr(config, "LLM_MODE", "hybrid")
    scheduled: list[tuple] = []
    monkeypatch.setattr(
        "app.api.workflow.submit_decision_background",
        lambda *args, **kwargs: scheduled.append(args),
    )

    response = client.post(
        "/api/workflow/cases/CASE-001/decision",
        json={"decision": "APPROVE", "rationale": "A sufficiently detailed rationale."},
    )
    assert response.status_code == 409
    assert "not awaiting analyst review" in response.json()["detail"]
    assert scheduled == []
