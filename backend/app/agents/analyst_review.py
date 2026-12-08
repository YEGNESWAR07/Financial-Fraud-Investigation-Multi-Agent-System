"""Analyst Review Node: mandatory human-in-the-loop decision gate."""

from __future__ import annotations

from typing import Any

from langgraph.types import interrupt

from app.agents.node_utils import finalize_node
from app.utils.helpers import utc_now

VALID_DECISIONS = {"APPROVE", "REJECT", "REQUEST_MORE_EVIDENCE"}


def analyst_review_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    review_payload = interrupt({
        "node": "analyst_review",
        "case_id": state.get("case_id"),
        "case_number": state.get("case_number"),
        "evidence_summary": state.get("evidence_summary", {}),
        "findings": state.get("findings", []),
        "verification_results": state.get("verification_results", []),
        "citations": state.get("citations", []),
        "retrieved_evidence": state.get("retrieved_evidence", []),
        "transactions": (state.get("case_input") or {}).get("transactions", []),
        "allowed_decisions": sorted(VALID_DECISIONS),
    })

    if not isinstance(review_payload, dict):
        return finalize_node(
            state,
            node_name="analyst_review",
            started_at=started,
            routing_decision="manual_review",
            status="FAILED",
            validation_result="INVALID_REVIEW_PAYLOAD",
            error_message="Analyst review payload must be an object",
            workflow_status="MANUAL_REVIEW",
        )

    decision = str(review_payload.get("decision", "")).upper()
    rationale = str(review_payload.get("rationale", "")).strip()
    if decision not in VALID_DECISIONS or len(rationale) < 10:
        return finalize_node(
            state,
            node_name="analyst_review",
            started_at=started,
            routing_decision="manual_review",
            status="FAILED",
            validation_result="INVALID_REVIEW_PAYLOAD",
            error_message=(
                "A valid decision and rationale of at least 10 characters are required"
            ),
            workflow_status="MANUAL_REVIEW",
        )

    analyst_decision = {
        "analyst_id": review_payload.get("analyst_id") or "analyst_01",
        "decision": decision,
        "rationale": rationale,
        "additional_notes": review_payload.get("additional_notes", ""),
        "decided_at": utc_now().isoformat(),
    }
    route = "policy_retrieval" if decision == "REQUEST_MORE_EVIDENCE" else "narrative"

    return finalize_node(
        state,
        node_name="analyst_review",
        started_at=started,
        routing_decision=route,
        validation_result="HUMAN_DECISION_RECORDED",
        analyst_decision=analyst_decision,
        analyst_decision_history=state.get("analyst_decision_history", [])
        + [analyst_decision],
        workflow_status="RUNNING" if route == "policy_retrieval" else "COMPLETED",
    )
