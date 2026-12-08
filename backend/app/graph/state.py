"""
Typed shared state for the LangGraph fraud investigation workflow.

The state is intentionally explicit: every node writes only its own sections,
and the full state is preserved for audit and human review.
"""

from __future__ import annotations

from typing import Any, TypedDict


class InvestigationState(TypedDict, total=False):
    # Case identity and raw input
    case_id: str
    case_number: str
    case_input: dict[str, Any]
    alert_data: dict[str, Any]

    # Resolution and evidence
    resolved_entities: dict[str, Any]
    retrieved_evidence: list[dict[str, Any]]
    retrieval_queries: list[str]
    retrieval_status: str
    citations: list[dict[str, Any]]

    # Agent outputs
    transaction_analysis: dict[str, Any]
    pattern_analysis: dict[str, Any]
    findings: list[dict[str, Any]]
    verification_results: list[dict[str, Any]]
    evidence_summary: dict[str, Any]

    # Human decision and final output
    analyst_decision: dict[str, Any]
    analyst_decision_history: list[dict[str, Any]]
    final_report: dict[str, Any]

    # Control and audit
    workflow_status: str
    current_node: str
    routing_history: list[dict[str, Any]]
    node_executions: list[dict[str, Any]]
    error_message: str | None
    model_config: dict[str, Any]

    # Serializable case key used to find the in-process live progress callback.
    # The callback itself is never stored in state or snapshots.
    _progress_case: str | None
