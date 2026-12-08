"""Policy Retrieval Node: retrieve top-3 approved evidence chunks per query."""

from __future__ import annotations

from typing import Any

from app.agents.node_utils import finalize_node
from app.rag.rag_service import RAGService
from app.rag.retriever import RetrievalError
from app.utils.helpers import get_logger, safe_error_message, utc_now

logger = get_logger(__name__)
rag_service = RAGService()


def policy_retrieval_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    alert = state.get("alert_data", {})

    try:
        rag_service.ensure_indexed()
        results = rag_service.retrieve_for_case(
            alert_type=alert.get("alert_type", ""),
            case_observations=alert.get("trigger_reason", ""),
            task="policy_retrieval",
        )
    except RetrievalError as exc:
        return finalize_node(
            state,
            node_name="policy_retrieval",
            started_at=started,
            routing_decision="manual_review",
            status="FAILED",
            validation_result="RETRIEVAL_FAILURE",
            error_message=(
                safe_error_message(exc) or "Knowledge retrieval is temporarily unavailable."
            ),
            workflow_status="MANUAL_REVIEW",
        )

    if not results:
        return finalize_node(
            state,
            node_name="policy_retrieval",
            started_at=started,
            routing_decision="manual_review",
            status="COMPLETED",
            validation_result="NO_RELEVANT_CHUNKS",
            error_message="No approved policy chunks were retrieved",
            workflow_status="MANUAL_REVIEW",
            retrieved_evidence=[],
            retrieval_status="MANUAL_REVIEW",
            citations=[],
        )

    citations = [
        {
            "chunk_id": item["chunk_id"],
            "source_document": item["source_document"],
            "page_number": item["page_number"],
            "score": item["score"],
            "citation": rag_service.format_citation(item),
            # Carried into the review payload so a hover can reveal the exact
            # approved passage behind this citation.
            "content": item.get("content", ""),
        }
        for item in results
    ]
    logger.info("Retrieved %d policy chunks for %s", len(results), alert.get("alert_id"))

    return finalize_node(
        state,
        node_name="policy_retrieval",
        started_at=started,
        routing_decision="transaction_analysis",
        validation_result="TOP_3_RETRIEVED",
        retrieved_evidence=results,
        retrieval_queries=state.get("retrieval_queries", [])
        + [f"policy_retrieval: {alert.get('alert_type', '')}"],
        retrieval_status="OK",
        citations=citations,
        workflow_status="RUNNING",
    )
