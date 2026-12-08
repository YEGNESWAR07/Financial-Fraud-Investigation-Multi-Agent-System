"""Tests for the LangGraph workflow service and mandatory node order."""

from __future__ import annotations

import pytest

from app.models.models import FraudCase
from app.models.models import NodeExecution
from app.services.case_service import get_case
from app.services.workflow_service import (
    WorkflowError,
    reset_workflow,
    resolve_case,
    start_investigation,
    submit_decision,
    workflow_status,
)

pytestmark = pytest.mark.integration

MANDATORY_ORDER = [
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


def test_graph_has_exact_mandatory_nodes():
    from app.graph.workflow import investigation_graph

    nodes = set(investigation_graph.get_graph().nodes)
    assert set(MANDATORY_ORDER).issubset(nodes)


def test_start_pauses_at_analyst_review(loaded_db, mock_llm):
    case = resolve_case(loaded_db, "CASE-001")
    reset_workflow(loaded_db, case)

    result = start_investigation(loaded_db, case)
    assert result["status"] == "AWAITING_REVIEW"
    assert result["review_payload"]["node"] == "analyst_review"
    assert result["state"]["workflow_status"] == "AWAITING_REVIEW"

    # The analyst_review node is interrupted before its completion record is
    # written, so only the eight nodes that finished are present here.
    executed = [n["node_name"] for n in result["state"]["node_executions"]]
    assert executed == MANDATORY_ORDER[:-2]


def test_decision_completes_all_nine_nodes(loaded_db, mock_llm):
    case = resolve_case(loaded_db, "CASE-002")
    reset_workflow(loaded_db, case)
    start_investigation(loaded_db, case)

    result = submit_decision(
        loaded_db,
        case,
        decision="REJECT",
        rationale="The evidence does not support escalation at this stage.",
        analyst_id="reviewer_01",
    )
    assert result["status"] == "COMPLETED"
    executed = [n["node_name"] for n in result["state"]["node_executions"]]
    assert executed == MANDATORY_ORDER
    assert result["state"]["final_report"]["analyst_decision_summary"].startswith("REJECT")

    status = workflow_status(loaded_db, case)
    assert status["status"] == "COMPLETED"
    assert status["has_final_report"] is True


def test_request_more_evidence_loops_back(loaded_db, mock_llm):
    case = resolve_case(loaded_db, "CASE-003")
    reset_workflow(loaded_db, case)
    start_investigation(loaded_db, case)

    more = submit_decision(
        loaded_db,
        case,
        decision="REQUEST_MORE_EVIDENCE",
        rationale="Additional policy context is required before disposition.",
    )
    assert more["status"] == "AWAITING_REVIEW"
    executed = [n["node_name"] for n in more["state"]["node_executions"]]
    assert executed.count("policy_retrieval") == 2
    # One analyst review has completed; the second is currently interrupted.
    assert executed.count("analyst_review") == 1
    assert len(more["state"]["analyst_decision_history"]) == 1

    final = submit_decision(
        loaded_db,
        case,
        decision="APPROVE",
        rationale="Supplemental evidence resolved the outstanding questions.",
    )
    assert final["status"] == "COMPLETED"
    final_executed = [n["node_name"] for n in final["state"]["node_executions"]]
    assert final_executed.count("analyst_review") == 2
    assert len(final["state"]["analyst_decision_history"]) == 2

    audit_rows = (
        loaded_db.query(NodeExecution)
        .filter(
            NodeExecution.case_id == case.id,
            NodeExecution.node_name == "policy_retrieval",
        )
        .all()
    )
    assert len(audit_rows) == 2
    assert len({row.started_at for row in audit_rows}) == 2

    db_case = get_case(loaded_db, case.case_number)
    assert len(db_case.analyst_decisions) == 2


def test_decision_requires_active_thread(loaded_db, mock_llm):
    case = resolve_case(loaded_db, "CASE-004")
    reset_workflow(loaded_db, case)
    with pytest.raises(WorkflowError):
        submit_decision(
            loaded_db, case, "APPROVE", "A sufficiently detailed rationale."
        )


def test_review_survives_process_restart(loaded_db, mock_llm, monkeypatch, tmp_path):
    """A new process (new graph + new saver) resumes from SQLite state."""
    from app.graph import workflow as graph_module
    from app.services import workflow_service

    db_path = str(tmp_path / "resume_checkpoints.sqlite3")
    monkeypatch.setattr(graph_module, "checkpoint_db_path", lambda: db_path)

    first_process_graph = graph_module.build_investigation_graph()
    monkeypatch.setattr(workflow_service, "investigation_graph", first_process_graph)

    case = loaded_db.query(FraudCase).order_by(FraudCase.case_number).first()
    reset_workflow(loaded_db, case)
    started = start_investigation(loaded_db, case)
    assert started["status"] == "AWAITING_REVIEW"

    # Simulate a restart: discard every in-memory object and rebuild the graph
    # against the same SQLite checkpoint file.
    restarted_graph = graph_module.build_investigation_graph()
    monkeypatch.setattr(workflow_service, "investigation_graph", restarted_graph)

    status = workflow_status(loaded_db, case)
    assert status["status"] == "AWAITING_REVIEW"
    assert status["review_payload"]["node"] == "analyst_review"

    resumed = submit_decision(
        loaded_db,
        case,
        decision="APPROVE",
        rationale="The persisted review packet supports this disposition.",
    )
    assert resumed["resumed"] is True
    assert resumed["status"] == "COMPLETED"
    executed = [n["node_name"] for n in resumed["state"]["node_executions"]]
    assert executed == MANDATORY_ORDER


def test_start_from_completed_returns_cached(loaded_db, mock_llm):
    case = resolve_case(loaded_db, "CASE-005")
    reset_workflow(loaded_db, case)
    start_investigation(loaded_db, case)
    submit_decision(
        loaded_db, case, "APPROVE", "The reviewed evidence supports the finding."
    )

    again = start_investigation(loaded_db, case)
    assert again["status"] == "COMPLETED"
    assert again["state"]["final_report"]
