"""Verifier Node: strict evidence validation for every agent finding."""

from __future__ import annotations

from typing import Any

from app.agents.deterministic import verify_findings
from app.agents.node_utils import finalize_node
from app.utils.helpers import utc_now


def verifier_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    findings = state.get("findings", [])
    checks = verify_findings(state)

    verified_findings = []
    verification_results = []
    for finding, check in zip(findings, checks):
        updated = dict(finding)
        updated["verification_status"] = check["status"]
        updated["verification_notes"] = check["reason"]
        verified_findings.append(updated)
        verification_results.append({
            "finding_id": finding.get("finding_id", ""),
            "statement": finding.get("statement", ""),
            "status": check["status"],
            "reason": check["reason"],
        })

    return finalize_node(
        state,
        node_name="verifier",
        started_at=started,
        routing_decision="evidence_summary",
        validation_result="VERIFICATION_COMPLETE",
        findings=verified_findings,
        verification_results=verification_results,
        workflow_status="RUNNING",
    )
