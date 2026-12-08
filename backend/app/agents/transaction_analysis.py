"""Transaction Analysis Node: record observed transaction facts with evidence."""

from __future__ import annotations

from typing import Any

from app.agents.deterministic import analyze_transactions
from app.agents.node_utils import finalize_node, make_findings
from app.utils.helpers import utc_now


def transaction_analysis_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    analysis = analyze_transactions(state)
    evidence_ids = [item["chunk_id"] for item in state.get("retrieved_evidence", [])]
    evidence_ids += [
        txn["transaction_id"]
        for txn in state.get("case_input", {}).get("transactions", [])
        if txn.get("transaction_id")
    ]
    findings = make_findings(analysis["facts"], "transaction_analysis", evidence_ids)

    return finalize_node(
        state,
        node_name="transaction_analysis",
        started_at=started,
        routing_decision="pattern_analysis",
        validation_result="DETERMINISTIC",
        transaction_analysis=analysis,
        findings=state.get("findings", []) + findings,
        workflow_status="RUNNING",
    )
