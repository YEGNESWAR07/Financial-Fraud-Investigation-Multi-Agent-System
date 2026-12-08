"""
Workflow service - orchestrates the LangGraph investigation with persistence.

LangGraph checkpoints live in SQLite, and this service mirrors every transition
into the audit tables. A case paused at analyst review therefore keeps both the
resumable graph state and the UI-facing snapshot across process restarts.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from langgraph.types import Command
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.graph.workflow import investigation_graph
from app.models.models import (
    AgentFinding,
    AnalystDecision,
    CaseNarrative,
    EvidenceSummary,
    FraudCase,
    NodeExecution,
    RetrievedEvidence,
)
from app.services.case_service import build_case_input, get_case, persist_state
from app.services.progress_registry import register, unregister
from app.utils.helpers import SAFE_ERROR_CODES, get_logger, safe_error_message

logger = get_logger(__name__)


class WorkflowError(RuntimeError):
    """Raised for invalid workflow state transitions."""


class WorkflowExecutionError(RuntimeError):
    """Controlled failure for graph execution, safe to expose to API clients."""

    def __init__(
        self,
        code: str = "WORKFLOW_EXECUTION_FAILED",
        correlation_id: str | None = None,
    ):
        self.code = code
        self.correlation_id = correlation_id or uuid.uuid4().hex[:12]
        self.public_message = SAFE_ERROR_CODES.get(
            code, "The request could not be completed. Please try again."
        )
        super().__init__(self.public_message)

    def as_detail(self) -> dict[str, str]:
        """Structured, internal-free payload for the API response."""
        return {
            "code": self.code,
            "message": self.public_message,
            "correlation_id": self.correlation_id,
        }


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=None) if parsed.tzinfo else parsed
    except (TypeError, ValueError):
        return None


class LiveProgressReporter:
    """Mirror completed nodes into SQLite while a graph invocation is running."""

    def __init__(self, case_number: str):
        self.case_number = case_number

    def __call__(self, payload: dict[str, Any]) -> None:
        record = payload.get("record") or {}
        node_name = record.get("node_name")
        if not node_name:
            return

        db = SessionLocal()
        try:
            case = (
                db.query(FraudCase)
                .filter(FraudCase.case_number == self.case_number)
                .first()
            )
            if case is None:
                return

            case.current_node = node_name
            reported_status = payload.get("workflow_status")
            if reported_status:
                case.workflow_status = reported_status
            elif case.workflow_status in {"PENDING", "INITIATED"}:
                case.workflow_status = "RUNNING"

            started_at = _parse_dt(record.get("started_at")) or datetime.now(timezone.utc)
            row = (
                db.query(NodeExecution)
                .filter(
                    NodeExecution.case_id == case.id,
                    NodeExecution.node_name == node_name,
                    NodeExecution.started_at == started_at,
                )
                .first()
            )
            if row is None:
                row = NodeExecution(id=str(uuid.uuid4()), case_id=case.id)
                db.add(row)

            row.node_name = node_name
            row.status = record.get("status", "COMPLETED")
            row.started_at = started_at
            row.completed_at = _parse_dt(record.get("completed_at")) or datetime.now(timezone.utc)
            row.validation_result = record.get("validation_result")
            row.routing_decision = record.get("routing_decision")
            row.model_used = record.get("model_used")
            row.embedding_model_used = record.get("embedding_model_used")
            row.error_message = record.get("error_message")
            row.execution_metadata = record.get("execution_metadata", {})
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.warning("Live progress update failed for %s: %s", node_name, exc)
        finally:
            db.close()


def thread_id_for(case: FraudCase) -> str:
    return f"thread-{case.case_number}"


def _config(case: FraudCase) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id_for(case)}}


def _config_for_thread(thread_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}}


def _checkpointer():
    """Return the checkpointer attached to the active compiled graph."""
    return getattr(investigation_graph, "checkpointer", None)


def _has_checkpoint(thread_id: str) -> bool:
    checkpointer = _checkpointer()
    if checkpointer is None:
        return False
    try:
        return checkpointer.get_tuple(_config_for_thread(thread_id)) is not None
    except Exception as exc:
        logger.warning("Could not read checkpoint for %s: %s", thread_id, exc)
        return False


def _delete_thread(thread_id: str) -> None:
    checkpointer = _checkpointer()
    if checkpointer is None:
        return
    try:
        checkpointer.delete_thread(thread_id)
    except Exception as exc:
        logger.warning("Could not delete checkpoint for %s: %s", thread_id, exc)


def _execute(graph_input: Any, case: FraudCase) -> dict[str, Any]:
    """Invoke the graph with a bounded progress registration and safe errors."""
    token = register(case.case_number, LiveProgressReporter(case.case_number))
    try:
        return investigation_graph.invoke(graph_input, _config(case))
    except WorkflowExecutionError:
        raise
    except Exception as exc:
        correlation_id = uuid.uuid4().hex[:12]
        logger.error(
            "Workflow execution failed for %s (correlation_id=%s)",
            case.case_number,
            correlation_id,
            exc_info=exc,
        )
        raise WorkflowExecutionError(correlation_id=correlation_id) from exc
    finally:
        unregister(case.case_number, token)


def _extract_interrupt(result: dict[str, Any]) -> dict[str, Any] | None:
    raw = result.get("__interrupt__")
    if not raw:
        return None
    first = raw[0]
    return getattr(first, "value", first)


def _snapshot_from_db(case: FraudCase) -> dict[str, Any]:
    return dict(case.state_snapshot or {})


def _cached_result(case: FraudCase, snapshot: dict[str, Any], status: str) -> dict[str, Any]:
    return {
        "case_id": case.id,
        "case_number": case.case_number,
        "thread_id": thread_id_for(case),
        "status": status,
        "workflow_status": status,
        "current_node": case.current_node,
        "review_payload": (
            snapshot.get("review_payload") if status == "AWAITING_REVIEW" else None
        ),
        "state": snapshot,
        "resumed": False,
    }


def _persisted_result(result: dict[str, Any], review: dict[str, Any] | None) -> dict[str, Any]:
    """Keep the review packet in the audit snapshot for post-restart status reads."""
    persisted = dict(result)
    persisted["review_payload"] = review
    return persisted


def start_investigation(
    db: Session, case: FraudCase, fresh: bool = False
) -> dict[str, Any]:
    """Run a case from alert intake up to the analyst review gate.

    ``fresh=True`` is used by the asynchronous HTTP start after the API has
    recorded a new RUNNING request. It deliberately ignores any older cached
    state so a restarted or previously failed case cannot appear to succeed
    without executing the graph.
    """
    thread_id = thread_id_for(case)
    snapshot = _snapshot_from_db(case)
    status = case.workflow_status

    if not fresh:
        if status in {"AWAITING_REVIEW", "RUNNING"} and snapshot and _has_checkpoint(thread_id):
            logger.info("Case %s already has a resumable workflow", case.case_number)
            return _cached_result(case, snapshot, status)

        if status == "COMPLETED" and snapshot:
            return _cached_result(case, snapshot, status)

    # A fresh run must not inherit a stale graph checkpoint from an earlier
    # failed or reset attempt.
    _delete_thread(thread_id)

    case_input = build_case_input(db, case)
    initial_state: dict[str, Any] = {
        "case_id": case.id,
        "case_number": case.case_number,
        "case_input": case_input,
        "workflow_status": "PENDING",
        "current_node": "alert_intake",
        "routing_history": [],
        "node_executions": [],
        "retrieved_evidence": [],
        "retrieval_queries": [],
        "citations": [],
        "findings": [],
        "verification_results": [],
        "analyst_decision_history": [],
        "error_message": None,
        "_progress_case": case.case_number,
    }

    logger.info("Starting investigation for %s", case.case_number)
    result = _execute(initial_state, case)
    review = _extract_interrupt(result)
    status = result.get("workflow_status", "ERROR")
    if review is not None:
        status = "AWAITING_REVIEW"
        result["workflow_status"] = status
        result["current_node"] = "analyst_review"

    persisted = _persisted_result(result, review)
    persist_state(db, case, persisted)

    return {
        "case_id": case.id,
        "case_number": case.case_number,
        "thread_id": thread_id,
        "status": status,
        "workflow_status": status,
        "current_node": result.get("current_node"),
        "review_payload": review,
        "state": persisted,
        "resumed": False,
    }


def start_investigation_background(identifier: str, fresh: bool = True) -> None:
    """Run a started investigation in a worker session for the HTTP API."""
    db = SessionLocal()
    try:
        case = resolve_case(db, identifier)
        start_investigation(db, case, fresh=fresh)
    except WorkflowExecutionError as exc:
        logger.error("Background investigation failed for %s: %s", identifier, exc.as_detail())
        _record_background_failure(db, identifier, exc.public_message)
    except Exception:
        logger.exception("Background investigation failed for %s", identifier)
        _record_background_failure(
            db,
            identifier,
            "The investigation could not start. Check the case data and try again.",
        )
    finally:
        db.close()


def _record_background_failure(db: Session, identifier: str, message: str) -> None:
    """Persist a controlled failure without exposing technical exception text."""
    db.rollback()
    case = get_case(db, identifier)
    if case is None:
        return
    snapshot = dict(case.state_snapshot or {})
    snapshot["error_message"] = message
    case.state_snapshot = snapshot
    case.workflow_status = "ERROR"
    case.current_node = None
    db.commit()


def _require_review_checkpoint(case: FraudCase) -> None:
    """Ensure a resumable review gate exists before any decision is applied."""
    if not _has_checkpoint(thread_id_for(case)):
        raise WorkflowError(
            f"No saved review state for {case.case_number}. Start the workflow first."
        )


def validate_decision_ready(case: FraudCase) -> None:
    """Check the human-review gate before a decision is accepted by the API."""
    if case.workflow_status != "AWAITING_REVIEW":
        raise WorkflowError(
            f"Case {case.case_number} is not awaiting analyst review "
            f"(status={case.workflow_status})."
        )
    _require_review_checkpoint(case)


def submit_decision(
    db: Session,
    case: FraudCase,
    decision: str,
    rationale: str,
    analyst_id: str | None = None,
    additional_notes: str = "",
    require_review_state: bool = True,
) -> dict[str, Any]:
    """Resume a paused graph with a human analyst decision.

    The HTTP layer validates the review gate before it schedules background
    work. A background worker therefore passes ``require_review_state=False``
    because the API has already moved the case to RUNNING; the checkpoint is
    still rechecked here so a reset cannot silently resume stale state.
    """
    thread_id = thread_id_for(case)
    if require_review_state:
        validate_decision_ready(case)
    else:
        _require_review_checkpoint(case)

    resume_payload = {
        "decision": decision,
        "rationale": rationale,
        "analyst_id": analyst_id or "analyst_01",
        "additional_notes": additional_notes,
    }
    logger.info("Resuming %s with decision %s", case.case_number, decision)
    result = _execute(Command(resume=resume_payload), case)

    review = _extract_interrupt(result)
    status = "AWAITING_REVIEW" if review is not None else result.get(
        "workflow_status", "COMPLETED"
    )
    if review is not None:
        result["workflow_status"] = status
        result["current_node"] = "analyst_review"

    persisted = _persisted_result(result, review)
    persist_state(db, case, persisted)

    return {
        "case_id": case.id,
        "case_number": case.case_number,
        "thread_id": thread_id,
        "status": status,
        "workflow_status": status,
        "current_node": result.get("current_node"),
        "review_payload": review,
        "state": persisted,
        "resumed": True,
    }


def submit_decision_background(
    identifier: str,
    decision: str,
    rationale: str,
    analyst_id: str | None = None,
    additional_notes: str = "",
) -> None:
    """Apply an accepted decision in a worker session for the HTTP API."""
    db = SessionLocal()
    try:
        case = resolve_case(db, identifier)
        submit_decision(
            db,
            case,
            decision=decision,
            rationale=rationale,
            analyst_id=analyst_id,
            additional_notes=additional_notes,
            require_review_state=False,
        )
    except WorkflowExecutionError as exc:
        logger.error(
            "Background decision failed for %s: %s", identifier, exc.as_detail()
        )
        _record_background_failure(db, identifier, exc.public_message)
    except WorkflowError as exc:
        logger.warning("Background decision rejected for %s: %s", identifier, exc)
        message = safe_error_message(str(exc)) or (
            "The decision could not be recorded. Submit it again after reviewing the case."
        )
        _record_background_failure(db, identifier, message)
    except Exception:
        logger.exception("Background decision failed for %s", identifier)
        _record_background_failure(
            db,
            identifier,
            "The decision could not be recorded. Check the review and try again.",
        )
    finally:
        db.close()


def workflow_status(db: Session, case: FraudCase) -> dict[str, Any]:
    """Return the latest persisted status, including live progress rows."""
    snapshot = _snapshot_from_db(case)
    completed = {
        item["node_name"]
        for item in snapshot.get("node_executions", [])
        if item.get("status") == "COMPLETED"
    }
    completed.update(
        row.node_name
        for row in db.query(NodeExecution).filter(
            NodeExecution.case_id == case.id,
            NodeExecution.status == "COMPLETED",
        )
    )
    status = case.workflow_status or "PENDING"
    return {
        "case_id": case.id,
        "case_number": case.case_number,
        "thread_id": thread_id_for(case),
        "status": status,
        "workflow_status": case.workflow_status,
        "current_node": case.current_node,
        "review_payload": snapshot.get("review_payload") if status == "AWAITING_REVIEW" else None,
        "completed_nodes": sorted(completed),
        "error_message": snapshot.get("error_message"),
        "has_final_report": bool(snapshot.get("final_report")),
    }


def reset_workflow(db: Session, case: FraudCase) -> dict[str, Any]:
    """Forget the saved graph state so the case can be run again from intake."""
    thread_id = thread_id_for(case)
    _delete_thread(thread_id)
    for model in (
        RetrievedEvidence,
        AgentFinding,
        NodeExecution,
        EvidenceSummary,
        AnalystDecision,
        CaseNarrative,
    ):
        db.query(model).filter(model.case_id == case.id).delete()
    case.workflow_status = "PENDING"
    case.current_node = None
    case.state_snapshot = None
    db.commit()
    return {
        "case_number": case.case_number,
        "thread_id": thread_id,
        "status": "PENDING",
        "message": "Workflow thread reset. Start the investigation again.",
    }


def resolve_case(db: Session, identifier: str) -> FraudCase:
    case = get_case(db, identifier)
    if case is None:
        raise WorkflowError(f"Case not found: {identifier}")
    return case


__all__ = [
    "WorkflowError",
    "WorkflowExecutionError",
    "start_investigation",
    "start_investigation_background",
    "submit_decision",
    "submit_decision_background",
    "validate_decision_ready",
    "workflow_status",
    "reset_workflow",
    "resolve_case",
    "thread_id_for",
]
