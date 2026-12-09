"""
Final read-only verification for the Financial Fraud Investigation System.

Checks the SQLite database, RAG index and top-3 retrieval, the mandatory
LangGraph node order, and read-only FastAPI endpoints. This script never
writes to the database or the vector index.

Run from backend/:
    python verify_final.py
"""

from __future__ import annotations

import json
import os
import sys
import warnings

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
warnings.filterwarnings("ignore", category=FutureWarning)

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database.connection import SessionLocal
from app.graph.workflow import investigation_graph
from app.main import app
from app.rag.ingest import INDEX_METADATA_PATH
from app.rag.retriever import retrieve
from app.rag.vector_store import collection_count

import app.models.models as _registered_models  # noqa: F401 - registers ORM tables

EXPECTED_NODES = [
    "alert_intake",
    "entity_resolution",
    "policy_retrieval",
    "transaction_analysis",
    "pattern_analysis",
    "verifier",
    "evidence_summary",
    "analyst_review",
    "narrative",
]

def main() -> None:
    print("=" * 72)
    print("FINAL APPLICATION VERIFICATION")
    print("=" * 72)

    with SessionLocal() as db:
        counts = {
            "cases": db.execute(text("SELECT COUNT(*) FROM fraud_cases")).scalar(),
            "customers": db.execute(text("SELECT COUNT(*) FROM customers")).scalar(),
            "transactions": db.execute(text("SELECT COUNT(*) FROM transactions")).scalar(),
            "alerts": db.execute(text("SELECT COUNT(*) FROM alerts")).scalar(),
            "narratives": db.execute(text("SELECT COUNT(*) FROM case_narratives")).scalar(),
        }
        first_case = db.execute(text("SELECT id FROM fraud_cases ORDER BY id LIMIT 1")).scalar()
    case_id = str(first_case) if first_case else "CASE-001"
    print(f"[1/4] Database counts: {counts}")
    assert counts["cases"] > 0
    assert counts["customers"] > 0
    assert counts["transactions"] > 0
    assert counts["alerts"] > 0
    assert counts["narratives"] <= counts["cases"]

    vector_count = collection_count()
    results = retrieve("red flags for repeated cash deposits below the reporting threshold")
    print(f"[2/4] RAG vectors: {vector_count}; top-{len(results)} citations returned")
    assert vector_count > 0
    assert 0 < len(results) <= 3
    assert len(results) == min(3, vector_count)
    assert all(
        item["chunk_id"]
        and item["source_document"].endswith(".pdf")
        and int(item["page_number"]) >= 1
        and 0.0 <= item["score"] <= 1.0
        for item in results
    )
    with open(INDEX_METADATA_PATH, "r", encoding="utf-8") as handle:
        index_metadata = json.load(handle)
    assert index_metadata["vectors_indexed"] == vector_count
    assert index_metadata["chunks_created"] == vector_count
    assert sum(doc["chunks"] for doc in index_metadata["documents"]) == vector_count
    assert all(doc["pages"] and doc["source_document"] for doc in index_metadata["documents"])

    graph_nodes = [node for node in investigation_graph.nodes if not node.startswith("__")]
    print(f"[3/4] Graph nodes: {' -> '.join(graph_nodes)}")
    assert graph_nodes == EXPECTED_NODES

    with TestClient(app) as client:
        endpoints = [
            "/health",
            "/api/system/llm-status",
            "/api/nodes",
            "/api/dashboard/stats",
            "/api/data/stats",
            "/api/cases",
            f"/api/cases/{case_id}",
            f"/api/cases/{case_id}/state",
            f"/api/cases/{case_id}/findings",
            f"/api/cases/{case_id}/evidence",
            f"/api/cases/{case_id}/executions",
            f"/api/cases/{case_id}/narrative",
            f"/api/workflow/cases/{case_id}/status",
            "/api/knowledge/status",
        ]
        for endpoint in endpoints:
            response = client.get(endpoint)
            print(f"[4/4] GET {endpoint} -> {response.status_code}")
            assert response.status_code == 200, f"{endpoint}: {response.text}"
        assert client.get("/api/nodes").json()["nodes"] == EXPECTED_NODES

    print("\nFINAL VERIFICATION OK - database, RAG, graph, and API are operational.")


if __name__ == "__main__":
    main()
