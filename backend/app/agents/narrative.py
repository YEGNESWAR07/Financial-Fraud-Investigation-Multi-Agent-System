"""Narrative Node: generate the evidence-cited final investigation report."""

from __future__ import annotations

import re
from typing import Any

from app.agents.deterministic import build_report, verified_reference_ids
from app.agents.llm_agent import call_llm_json, llm_enabled_for
from app.agents.node_utils import finalize_node
from app.prompts.agent_prompts import build_narrative_prompt
from app.schemas.agent_schemas import NarrativeOutput
from app.utils.config import LLM_MODEL
from app.utils.helpers import get_logger, utc_now

logger = get_logger(__name__)

_CLAIM_FIELDS = ("facts", "indicators", "hypotheses")


def _references_allowed_id(text: str, allowed_ids: set[str]) -> bool:
    """Return true when a claim names a verified finding or policy chunk."""
    for identifier in allowed_ids:
        pattern = rf"(?<![A-Za-z0-9_-]){re.escape(identifier)}(?![A-Za-z0-9_-])"
        if re.search(pattern, text):
            return True
    return False


def _grounded_prompt(state: dict[str, Any], allowed_ids: set[str]) -> str:
    """Extend the compact prompt with the only ids the model may cite."""
    base = build_narrative_prompt(state)
    allowed = ", ".join(sorted(allowed_ids))
    return (
        f"{base}\nAllowed ids: {allowed}\n"
        "Every string in facts, indicators, and hypotheses must include at "
        "least one allowed id. Do not invent identifiers."
    )


def _validated_model_report(
    model_report: dict[str, Any], allowed_ids: set[str]
) -> dict[str, Any] | None:
    """Return model prose only when every claim cites verified state."""
    if not isinstance(model_report, dict) or not allowed_ids:
        return None

    narrative_text = model_report.get("narrative_text")
    if not isinstance(narrative_text, str) or not narrative_text.strip():
        return None

    claims: list[Any] = []
    for field in _CLAIM_FIELDS:
        values = model_report.get(field) or []
        if not isinstance(values, list):
            return None
        claims.extend(values)
    if not claims:
        return None

    for claim in claims:
        if not isinstance(claim, str) or not claim.strip():
            return None
        if not _references_allowed_id(claim, allowed_ids):
            return None

    decision_summary = model_report.get("analyst_decision_summary")
    if not isinstance(decision_summary, str):
        decision_summary = ""

    return {
        "narrative_text": narrative_text,
        **{
            field: [
                item.strip()
                for item in (model_report.get(field) or [])[:3]
                if isinstance(item, str) and item.strip()
            ]
            for field in _CLAIM_FIELDS
        },
        "analyst_decision_summary": decision_summary,
    }


def narrative_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    report = build_report(state)
    validation_result = "DETERMINISTIC"

    # The deterministic report is always complete. hybrid/full modes let the
    # local model rewrite it; model claims must cite verified finding or chunk
    # ids, and any unverified output is discarded in favor of that report.
    if llm_enabled_for("narrative"):
        try:
            allowed_ids = verified_reference_ids(state)
            model_report = call_llm_json(
                "narrative", _grounded_prompt(state, allowed_ids), NarrativeOutput
            )
            accepted = _validated_model_report(model_report, allowed_ids)
            if accepted is None:
                logger.warning(
                    "Narrative model output for %s cited no verified ids; "
                    "deterministic report used",
                    state.get("case_number", ""),
                )
            else:
                report.update(accepted)
                validation_result = "SCHEMA_VALID"
        except Exception as exc:  # pragma: no cover - model is optional here
            logger.warning(
                "Narrative model unavailable for %s; deterministic report used: %s",
                state.get("case_number", ""),
                exc,
            )

    return finalize_node(
        state,
        node_name="narrative",
        started_at=started,
        routing_decision="end",
        validation_result=validation_result,
        model_used=LLM_MODEL if validation_result == "SCHEMA_VALID" else "deterministic",
        final_report=report,
        workflow_status="COMPLETED",
    )
