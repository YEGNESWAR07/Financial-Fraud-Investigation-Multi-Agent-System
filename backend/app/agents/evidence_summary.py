"""Evidence Summary Node: consolidate verified evidence for human review."""

from __future__ import annotations

from typing import Any

from app.agents.deterministic import build_evidence_summary
from app.agents.node_utils import finalize_node
from app.utils.helpers import utc_now


def evidence_summary_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    summary = build_evidence_summary(state)
    return finalize_node(
        state,
        node_name="evidence_summary",
        started_at=started,
        routing_decision="analyst_review",
        validation_result="DETERMINISTIC",
        evidence_summary=summary,
        workflow_status="AWAITING_REVIEW",
    )
