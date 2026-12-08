"""Tests for live workflow progress mirrored into SQLite."""

import threading
from datetime import datetime, timezone

from app.agents.node_utils import execution_record, finalize_node
from app.models.models import FraudCase, NodeExecution
from app.services import progress_registry
from app.services.workflow_service import LiveProgressReporter, workflow_status


def test_finalize_node_notifies_progress_registry():
    calls = []
    token = progress_registry.register("CASE-001", calls.append)
    try:
        state = {
            "routing_history": [],
            "node_executions": [],
            "_progress_case": "CASE-001",
        }
        result = finalize_node(
            state,
            node_name="alert_intake",
            started_at=datetime.now(timezone.utc),
            routing_decision="next_node",
            workflow_status="RUNNING",
        )
    finally:
        progress_registry.unregister("CASE-001", token)

    assert result["current_node"] == "alert_intake"
    assert len(calls) == 1
    assert calls[0]["record"]["node_name"] == "alert_intake"
    assert calls[0]["record"]["status"] == "COMPLETED"
    assert calls[0]["workflow_status"] == "RUNNING"


def test_reporter_writes_live_status_and_workflow_status_reads_it(loaded_db):
    case = (
        loaded_db.query(FraudCase)
        .filter(FraudCase.case_number == "CASE-001")
        .one()
    )
    loaded_db.query(NodeExecution).filter(NodeExecution.case_id == case.id).delete()
    case.workflow_status = "PENDING"
    case.current_node = None
    loaded_db.commit()

    record = execution_record(
        node_name="transaction_analysis",
        started_at=datetime.now(timezone.utc),
        status="COMPLETED",
        routing_decision="next_node",
        validation_result="SCHEMA_VALID",
    )
    LiveProgressReporter("CASE-001")({
        "record": record,
        "workflow_status": "RUNNING",
    })

    row = (
        loaded_db.query(NodeExecution)
        .filter(
            NodeExecution.case_id == case.id,
            NodeExecution.node_name == "transaction_analysis",
        )
        .one()
    )
    assert row.status == "COMPLETED"
    assert row.validation_result == "SCHEMA_VALID"

    status = workflow_status(loaded_db, case)
    assert status["workflow_status"] == "RUNNING"
    assert status["current_node"] == "transaction_analysis"
    assert "transaction_analysis" in status["completed_nodes"]


def test_registration_tokens_are_concurrency_safe():
    first_calls = []
    second_calls = []
    first_token = progress_registry.register("CASE-CONCURRENT", first_calls.append)
    second_token = progress_registry.register("CASE-CONCURRENT", second_calls.append)

    errors = []

    def cleanup(token):
        try:
            progress_registry.unregister("CASE-CONCURRENT", token)
        except Exception as exc:  # pragma: no cover - fails the test if raised
            errors.append(exc)

    threads = [
        threading.Thread(target=cleanup, args=(first_token,)),
        threading.Thread(target=cleanup, args=(second_token,)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    progress_registry.report("CASE-CONCURRENT", {"record": {"node_name": "verifier"}})
    assert first_calls == []
    assert second_calls == []
    # A stale token from an earlier registration cannot remove a newer callback.
    new_calls = []
    new_token = progress_registry.register("CASE-CONCURRENT", new_calls.append)
    assert progress_registry.unregister("CASE-CONCURRENT", first_token) is False
    progress_registry.report("CASE-CONCURRENT", {"record": {"node_name": "narrative"}})
    assert len(new_calls) == 1
    assert progress_registry.unregister("CASE-CONCURRENT", new_token) is True
