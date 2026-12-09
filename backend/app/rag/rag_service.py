"""
High-level RAG service used by LangGraph nodes.

Keeps retrieval query design and citation formatting out of agent code so the
agents only consume evidence with source metadata.
"""

from __future__ import annotations

from typing import Any

from app.rag.external_search import (
    ExternalSearchError,
    official_search_query,
    search_official_sources,
)
from app.rag.ingest import ingest_knowledge_pack
from app.rag.loader import load_document_names
from app.rag.retriever import RetrievalError, retrieve
from app.rag.vector_store import collection_count
from app.utils.config import (
    EXTERNAL_SEARCH_MIN_LOCAL_SCORE,
    TOP_K_RETRIEVAL,
    TAVILY_API_KEY,
)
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
            if not load_document_names():
                logger.info("No local knowledge PDFs found; external fallback may be used")
                return {"status": "no_local_documents", "vector_count": 0}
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
        local_results = self.retrieve(query, top_k=top_k)
        if local_results and max(item.get("score", 0.0) for item in local_results) >= (
            EXTERNAL_SEARCH_MIN_LOCAL_SCORE
        ):
            return local_results
        if local_results and not TAVILY_API_KEY:
            return local_results

        try:
            external_results = search_official_sources(
                official_search_query(alert_type),
                top_k=top_k or self.top_k,
            )
            return external_results or local_results
        except ExternalSearchError as exc:
            logger.warning("External fallback failed: %s", exc)
            if local_results:
                return local_results
            raise RetrievalError(str(exc)) from exc

    @staticmethod
    def format_citation(result: dict[str, Any]) -> str:
        """Return a stable human-readable citation string."""
        if result.get("source_type") == "EXTERNAL":
            return (
                f"{result.get('source_document', 'Official source')}. "
                f"{result.get('source_url', '')}"
            ).strip()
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
