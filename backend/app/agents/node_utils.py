"""Shared helpers for LangGraph node implementations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from app.utils.config import EMBEDDING_MODEL
from app.utils.helpers import utc_now


def execution_record(
    node_name: str,
    started_at: datetime,
    status: str,
    routing_decision: str,
    validation_result: str | None = None,
    error_message: str | None = None,
    metadata: dict[str, Any] | None = None,
    model_used: str | None = None,
) -> dict[str, Any]:
    return {
        "node_name": node_name,
        "status": status,
        "started_at": started_at.isoformat(),
        "completed_at": utc_now().isoformat(),
        "validation_result": validation_result,
        "routing_decision": routing_decision,
        "model_used": model_used or "deterministic",
        "embedding_model_used": EMBEDDING_MODEL,
        "error_message": error_message,
        "execution_metadata": metadata or {},
    }


def finalize_node(
    state: dict[str, Any],
    node_name: str,
    started_at: datetime,
    routing_decision: str,
    status: str = "COMPLETED",
    validation_result: str | None = None,
    error_message: str | None = None,
    metadata: dict[str, Any] | None = None,
    model_used: str | None = None,
    **updates: Any,
) -> dict[str, Any]:
    """Build a partial state update with audit fields appended."""
    result: dict[str, Any] = dict(updates)
    result["current_node"] = node_name
    result["routing_history"] = state.get("routing_history", []) + [
        {"node": node_name, "route": routing_decision}
    ]
    record = execution_record(
        node_name=node_name,
        started_at=started_at,
        status=status,
        routing_decision=routing_decision,
        validation_result=validation_result,
        error_message=error_message,
        metadata=metadata,
        model_used=model_used,
    )
    result["node_executions"] = state.get("node_executions", []) + [record]

    # Mirror the transition immediately for live dashboards. State carries only
    # a serializable case key; the callback lives in the progress registry.
    case_number = state.get("_progress_case")
    if case_number:
        try:
            from app.services.progress_registry import report
            report(case_number, {
                "record": record,
                "workflow_status": result.get("workflow_status"),
            })
        except Exception as exc:  # pragma: no cover - defensive progress path
            from app.utils.helpers import get_logger
            get_logger(__name__).warning(
                "Live progress update failed for %s: %s", node_name, exc
            )

    return result


def make_findings(
    raw_findings: list[dict[str, Any]],
    agent_name: str,
    valid_evidence_ids: list[str],
) -> list[dict[str, Any]]:
    """Normalize, sanitize, and identifier-tag agent findings."""
    valid = set(valid_evidence_ids)
    findings = []
    for item in raw_findings:
        refs = [ref for ref in item.get("evidence_refs", []) if ref in valid]
        notes = item.get("notes", "")
        if item.get("evidence_refs") and not refs:
            notes = f"{notes} Supplied evidence references were not found in state.".strip()
        findings.append({
            "finding_id": f"FND-{uuid.uuid4().hex[:8].upper()}",
            "agent_name": agent_name,
            "finding_type": item.get("finding_type", "HYPOTHESIS"),
            "statement": item.get("statement", ""),
            "evidence_refs": refs,
            "confidence": item.get("confidence", "MEDIUM"),
            "notes": notes,
            "verification_status": "PENDING",
            "verification_notes": "",
        })
    return findings
