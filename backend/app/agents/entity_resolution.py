"""Entity Resolution Node: resolve customers and accounts from supplied data."""

from __future__ import annotations

from typing import Any

from app.agents.deterministic import resolve_entities
from app.agents.node_utils import finalize_node
from app.utils.helpers import utc_now


def entity_resolution_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    resolved = resolve_entities(state)
    return finalize_node(
        state,
        node_name="entity_resolution",
        started_at=started,
        routing_decision="policy_retrieval",
        validation_result="DETERMINISTIC",
        resolved_entities=resolved,
        workflow_status="RUNNING",
    )
