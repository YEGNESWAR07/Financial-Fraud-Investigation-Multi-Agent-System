"""
High-level RAG service used by LangGraph nodes.

Keeps retrieval query design and citation formatting out of agent code so the
agents only consume evidence with source metadata.
"""

from __future__ import annotations

from typing import Any

from app.rag.ingest import ingest_knowledge_pack
from app.rag.retriever import RetrievalError, retrieve
from app.rag.vector_store import collection_count
from app.utils.config import TOP_K_RETRIEVAL
from app.utils.helpers import get_logger

logger = get_logger(__name__)

TASK_QUERY_TEMPLATES = {
    "policy_retrieval": "Approved fraud procedures for {alert_type}",
    "transaction_analysis": "Transaction analysis red flags for {alert_type}",
    "pattern_analysis": "Behavioral indicators and typology guidance for {alert_type}",
    "verification": "Evidence standards and verifier review for {alert_type}",
    "evidence_summary": "Evidence summary and citation requirements for {alert_type}",
    "narrative": "Narrative report standards for {alert_type}",
}


class RAGService:
    """Task-focused wrapper around top-3 vector retrieval."""

    def __init__(self, top_k: int = TOP_K_RETRIEVAL):
        self.top_k = top_k

    def ensure_indexed(self) -> dict:
        """Populate the vector index on first use if it is empty."""
        if collection_count() == 0:
            logger.info("Knowledge index is empty; running ingestion")
            return ingest_knowledge_pack()
        return {"status": "already_indexed", "vector_count": collection_count()}

    def retrieve(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        """Retrieve approved evidence for an explicit query."""
        return retrieve(query, top_k=top_k or self.top_k)

    def retrieve_for_case(
        self,
        alert_type: str,
        case_observations: str,
        task: str = "policy_retrieval",
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        """Build a focused query from the alert and retrieve top-3 evidence."""
        template = TASK_QUERY_TEMPLATES.get(task, "{alert_type}")
        focus = template.format(alert_type=alert_type or "suspicious activity")
        observations = " ".join((case_observations or "").split())[:600]
        query = f"{focus}. Case observations: {observations}".strip()
        logger.debug("RAG query for %s: %s", task, query)
        return self.retrieve(query, top_k=top_k)

    @staticmethod
    def format_citation(result: dict[str, Any]) -> str:
        """Return a stable human-readable citation string."""
        return (
            f"{result.get('source_document', 'unknown')} "
            f"(p. {result.get('page_number', 0)}, "
            f"chunk {result.get('chunk_id', 'unknown')})"
        )

    def build_context_block(self, results: list[dict[str, Any]]) -> str:
        """Build a compact cited context block for prompts and summaries."""
        lines = []
        for index, result in enumerate(results, start=1):
            lines.append(
                f"[{index}] {self.format_citation(result)} "
                f"(score={result.get('score', 0):.2f})\n"
                f"{result.get('content', '')}"
            )
        return "\n\n".join(lines)


__all__ = ["RAGService", "RetrievalError"]
