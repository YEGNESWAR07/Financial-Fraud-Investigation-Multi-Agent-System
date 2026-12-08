"""Controlled API failures, provider selection, dashboard aggregation, and CORS."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.api import workflow as workflow_api
from app.llm import provider as provider_module
from app.models.models import Alert, FraudCase
from app.services import workflow_service
from app.services.workflow_service import (
    WorkflowExecutionError,
    reset_workflow,
    start_investigation,
)
from app.utils import config

pytestmark = pytest.mark.integration

MISSING_CASE = "CASE-DOES-NOT-EXIST"


@pytest.fixture
def client(shared_client, loaded_db):
    return shared_client


@pytest.mark.parametrize(
    "method,path",
    [
        ("post", f"/api/workflow/cases/{MISSING_CASE}/start"),
        ("get", f"/api/workflow/cases/{MISSING_CASE}/status"),
        ("post", f"/api/workflow/cases/{MISSING_CASE}/decision"),
        ("post", f"/api/workflow/cases/{MISSING_CASE}/reset"),
        ("get", f"/api/workflow/cases/{MISSING_CASE}/decisions"),
    ],
)
def test_missing_case_returns_404(client, method, path):
    response = client.request(
        method,
        path,
        json={"decision": "APPROVE", "rationale": "A sufficiently detailed rationale."},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == f"Case not found: {MISSING_CASE}"


def test_decision_without_active_thread_returns_409(client, loaded_db):
    case = loaded_db.query(FraudCase).order_by(FraudCase.case_number).first()
    reset_workflow(loaded_db, case)

    response = client.post(
        f"/api/workflow/cases/{case.case_number}/decision",
        json={
            "decision": "APPROVE",
            "rationale": "A sufficiently detailed rationale.",
        },
    )
    assert response.status_code == 409
    assert "not awaiting analyst review" in response.json()["detail"]


def test_service_wraps_graph_failure_with_correlation_id(loaded_db, mock_llm, monkeypatch):
    from app.services import workflow_service

    case = loaded_db.query(FraudCase).order_by(FraudCase.case_number).first()
    reset_workflow(loaded_db, case)

    class FailingGraph:
        checkpointer = None

        def invoke(self, *args, **kwargs):
            raise RuntimeError(
                "HTTPConnectionPool(host='localhost'): WinError 10061 secret-path"
            )

    monkeypatch.setattr(workflow_service, "investigation_graph", FailingGraph())

    with pytest.raises(WorkflowExecutionError) as excinfo:
        start_investigation(loaded_db, case)

    error = excinfo.value
    assert error.code == "WORKFLOW_EXECUTION_FAILED"
    assert error.correlation_id
    assert "HTTPConnectionPool" not in str(error)
    assert "secret-path" not in str(error)


def test_background_failure_is_recorded_with_safe_message(loaded_db, monkeypatch):
    case = loaded_db.query(FraudCase).order_by(FraudCase.case_number).first()
    reset_workflow(loaded_db, case)

    def fail(db, active_case, **kwargs):
        raise WorkflowExecutionError(correlation_id="bg-123456")

    monkeypatch.setattr(workflow_service, "start_investigation", fail)
    workflow_service.start_investigation_background(case.case_number, fresh=True)

    loaded_db.expire_all()
    refreshed = (
        loaded_db.query(FraudCase)
        .filter(FraudCase.case_number == case.case_number)
        .one()
    )
    status = workflow_service.workflow_status(loaded_db, refreshed)
    assert status["status"] == "ERROR"
    assert status["error_message"]
    assert "HTTPConnectionPool" not in status["error_message"]
    assert "bg-123456" not in status["error_message"]


def test_start_always_returns_async_accepted_without_review_payload(
    client, loaded_db, mock_llm
):
    case_number = "CASE-002"
    assert client.post(f"/api/workflow/cases/{case_number}/reset").status_code == 200

    first = client.post(f"/api/workflow/cases/{case_number}/start")
    assert first.status_code == 202
    assert first.json()["status"] == "RUNNING"
    assert first.json()["review_payload"] is None

    review_status = client.get(f"/api/workflow/cases/{case_number}/status").json()
    assert review_status["status"] == "AWAITING_REVIEW"
    assert review_status["review_payload"]

    second = client.post(f"/api/workflow/cases/{case_number}/start")
    assert second.status_code == 202
    assert second.json()["status"] == "RUNNING"
    assert second.json()["review_payload"] is None
    assert (
        client.get(f"/api/workflow/cases/{case_number}/status").json()["status"]
        == "AWAITING_REVIEW"
    )


def test_stale_running_state_restarts_fresh(loaded_db, mock_llm):
    from app.services.workflow_service import resolve_case, workflow_status

    case = resolve_case(loaded_db, "CASE-003")
    reset_workflow(loaded_db, case)
    start_investigation(loaded_db, case)
    assert workflow_status(loaded_db, case)["status"] == "AWAITING_REVIEW"

    case.workflow_status = "RUNNING"
    snapshot = dict(case.state_snapshot or {})
    snapshot["review_payload"] = None
    case.state_snapshot = snapshot
    loaded_db.commit()

    restarted = start_investigation(loaded_db, case, fresh=True)
    assert restarted["status"] == "AWAITING_REVIEW"
    assert restarted["review_payload"]


def test_execution_failure_maps_to_structured_502(client, loaded_db, monkeypatch):
    def fail(db, case, **kwargs):
        raise WorkflowExecutionError(correlation_id="corr-123456")

    monkeypatch.setattr(workflow_api, "submit_decision", fail)

    case = loaded_db.query(FraudCase).order_by(FraudCase.case_number).first()
    response = client.post(
        f"/api/workflow/cases/{case.case_number}/decision",
        json={"decision": "APPROVE", "rationale": "A sufficiently detailed rationale."},
    )
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert detail["code"] == "WORKFLOW_EXECUTION_FAILED"
    assert detail["correlation_id"] == "corr-123456"
    assert "try again" in detail["message"].lower()
    assert "traceback" not in str(detail).lower()


def test_background_decision_failure_is_sanitized(loaded_db, monkeypatch):
    """Worker errors reach the case snapshot without raw exception details."""
    case = loaded_db.query(FraudCase).order_by(FraudCase.case_number).first()
    reset_workflow(loaded_db, case)

    def fail(*args, **kwargs):
        raise RuntimeError(
            "HTTPConnectionPool(host='localhost'): WinError 10061 char 506 secret-path"
        )

    monkeypatch.setattr(workflow_service, "submit_decision", fail)
    workflow_service.submit_decision_background(
        case.case_number,
        "APPROVE",
        "A sufficiently detailed rationale.",
        "analyst_01",
    )

    loaded_db.expire_all()
    refreshed = (
        loaded_db.query(FraudCase)
        .filter(FraudCase.case_number == case.case_number)
        .one()
    )
    status = workflow_service.workflow_status(loaded_db, refreshed)
    assert status["status"] == "ERROR"
    assert status["error_message"]
    for technical in ("HTTPConnectionPool", "WinError", "char 506", "secret-path"):
        assert technical not in status["error_message"]


def test_dashboard_severity_mix_is_aggregated(client, loaded_db):
    case = loaded_db.query(FraudCase).first()
    loaded_db.query(Alert).delete()
    loaded_db.flush()
    for index, severity in enumerate(("HIGH", "HIGH", "LOW")):
        loaded_db.add(
            Alert(
                case_id=case.id,
                alert_id=f"ALT-MIX-{index}",
                alert_type="Structuring",
                trigger_reason="Synthetic aggregation test",
                severity=severity,
                alert_timestamp=datetime.now(timezone.utc),
            )
        )
    loaded_db.commit()

    response = client.get("/api/dashboard/severity-mix")
    assert response.status_code == 200
    assert response.json() == {
        "total_alerts": 3,
        "severities": [
            {"severity": "HIGH", "count": 2},
            {"severity": "LOW", "count": 1},
        ],
    }


def test_llm_status_uses_configured_provider(client, monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"models": [{"name": "fake-model"}]}

    class FakeProvider:
        base_url = "http://fake.local"

        def __init__(self, **kwargs):
            pass

        def get_model_name(self):
            return "fake-model"

    monkeypatch.setitem(provider_module._PROVIDERS, "fake-status", FakeProvider)
    monkeypatch.setattr(config, "LLM_PROVIDER", "fake-status")
    monkeypatch.setattr("app.api.system.requests.get", lambda *a, **k: FakeResponse())

    data = client.get("/api/system/llm-status").json()
    assert data["provider"] == "fake-status"
    assert data["model"] == "fake-model"
    assert data["base_url"] == "http://fake.local"
    assert data["status"] == "ready"
    assert "ollama" not in data["message"].lower()


def test_cors_allows_only_frontend_methods_and_headers(client):
    preflight_headers = {
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    }
    response = client.options(
        "/api/workflow/cases/CASE-001/start", headers=preflight_headers
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    allowed_methods = response.headers["access-control-allow-methods"]
    assert "GET" in allowed_methods
    assert "POST" in allowed_methods
    assert "DELETE" in allowed_methods
    assert "PUT" not in allowed_methods

    blocked = client.options(
        "/api/workflow/cases/CASE-001/start",
        headers={**preflight_headers, "Access-Control-Request-Headers": "x-secret"},
    )
    assert blocked.status_code == 400
