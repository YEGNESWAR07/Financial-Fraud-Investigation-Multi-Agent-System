"""Pattern Analysis Node: frame typology indicators and hypotheses cautiously."""

from __future__ import annotations

from typing import Any

from app.agents.deterministic import analyze_patterns
from app.agents.llm_agent import call_llm_json, llm_enabled_for
from app.agents.node_utils import finalize_node, make_findings
from app.prompts.agent_prompts import build_pattern_analysis_prompt
from app.schemas.agent_schemas import PatternAnalysisOutput
from app.utils.config import LLM_MODEL
from app.utils.helpers import get_logger, utc_now

logger = get_logger(__name__)


def _allowed_policy_ids(state: dict[str, Any]) -> set[str]:
    """Collect chunk ids the model is allowed to cite in pattern findings."""
    return {
        str(item.get("chunk_id", "")).strip()
        for item in state.get("retrieved_evidence", [])
        if isinstance(item, dict) and str(item.get("chunk_id", "")).strip()
    }


def _grounded_prompt(state: dict[str, Any], allowed_ids: set[str]) -> str:
    base = build_pattern_analysis_prompt(state)
    return (
        f"{base}\nAllowed evidence ids: {', '.join(sorted(allowed_ids))}\n"
        "Every finding must cite at least one allowed id. Keep findings tentative "
        "and do not invent identifiers."
    )


def _accepted_analysis(
    payload: dict[str, Any], allowed_ids: set[str]
) -> dict[str, Any] | None:
    """Return model output only when its findings cite supplied policy chunks."""
    if not isinstance(payload, dict) or not allowed_ids:
        return None

    summary = payload.get("summary")
    raw_findings = payload.get("findings")
    if not isinstance(summary, str) or len(summary.strip()) < 10:
        return None
    if not isinstance(raw_findings, list) or not raw_findings:
        return None

    findings: list[dict[str, Any]] = []
    for item in raw_findings[:3]:
        if not isinstance(item, dict):
            return None
        statement = item.get("statement")
        finding_type = item.get("finding_type")
        refs = item.get("evidence_refs") or []
        if not isinstance(statement, str) or len(statement.strip()) < 8:
            return None
        if finding_type not in {"INDICATOR", "HYPOTHESIS"}:
            return None
        if not isinstance(refs, list) or not any(ref in allowed_ids for ref in refs):
            return None
        findings.append({
            "finding_type": finding_type,
            "statement": statement.strip(),
            "evidence_refs": [ref for ref in refs if ref in allowed_ids],
            "confidence": item.get("confidence", "MEDIUM"),
            "notes": str(item.get("notes", "")),
        })

    return {"summary": summary.strip(), "findings": findings}


def pattern_analysis_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    analysis = analyze_patterns(state)
    validation_result = "DETERMINISTIC"
    model_used = "deterministic"

    # full mode allows the local model to reframe typology indicators. Every
    # claim must cite a retrieved policy chunk; otherwise the deterministic
    # analysis is used. hybrid and deterministic modes never call the model.
    if llm_enabled_for("pattern_analysis"):
        try:
            allowed_ids = _allowed_policy_ids(state)
            model_result = call_llm_json(
                "pattern_analysis",
                _grounded_prompt(state, allowed_ids),
                PatternAnalysisOutput,
            )
            accepted = _accepted_analysis(model_result, allowed_ids)
            if accepted is None:
                logger.warning(
                    "Pattern model output for %s cited no supplied policy chunks; "
                    "deterministic analysis used",
                    state.get("case_number", ""),
                )
            else:
                analysis = accepted
                validation_result = "SCHEMA_VALID"
                model_used = LLM_MODEL
        except Exception as exc:  # pragma: no cover - model is optional here
            logger.warning(
                "Pattern model unavailable for %s; deterministic analysis used: %s",
                state.get("case_number", ""),
                exc,
            )

    evidence_ids = [
        item["chunk_id"]
        for item in state.get("retrieved_evidence", [])
        if isinstance(item, dict) and item.get("chunk_id")
    ]
    evidence_ids += [
        txn["transaction_id"]
        for txn in state.get("case_input", {}).get("transactions", [])
        if txn.get("transaction_id")
    ]
    findings = make_findings(analysis["findings"], "pattern_analysis", evidence_ids)

    return finalize_node(
        state,
        node_name="pattern_analysis",
        started_at=started,
        routing_decision="verifier",
        validation_result=validation_result,
        model_used=model_used,
        pattern_analysis=analysis,
        findings=state.get("findings", []) + findings,
        workflow_status="RUNNING",
    )
