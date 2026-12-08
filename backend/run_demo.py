"""
End-to-end demonstration of the Financial Fraud Investigation Multi-Agent System.

This script runs one complete, deterministic investigation:

    python run_demo.py [CASE-NUMBER]

Default case: CASE-001. The analysis path makes no model calls, so a case reaches
the analyst gate in seconds. Set LLM_MODE=hybrid in the environment to let the
local model rewrite only the final narrative after the analyst decision; use
LLM_MODE=full to also allow evidence-grounded pattern reframing.

Prerequisites:
1. Synthetic CSV data exists at ../synthetic_data (relative to backend/).
2. Dependencies from requirements.txt are installed.
3. Ollama is running with qwen2.5:7b only if the optional narrative rewrite is enabled.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
import warnings

# Silence framework noise before TensorFlow/Keras are imported by the RAG stack.
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("PYTHONUNBUFFERED", "1")
warnings.filterwarnings("ignore", category=FutureWarning)

# Windows consoles often use cp1252; force UTF-8 so model text never breaks printing.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

from app.database.connection import SessionLocal
from app.rag.ingest import ingest_knowledge_pack
from app.services.data_loader import load_synthetic_data
from app.services.workflow_service import (
    reset_workflow,
    resolve_case,
    start_investigation,
    submit_decision,
)


def main() -> None:
    case_number = sys.argv[1] if len(sys.argv) > 1 else "CASE-001"

    print("=" * 72)
    print("FINANCIAL FRAUD INVESTIGATION MULTI-AGENT SYSTEM - LIVE DEMO")
    print("=" * 72)

    print("\n[1/5] Verifying synthetic data ...")
    load_synthetic_data()

    print("\n[2/5] Verifying knowledge index ...")
    stats = ingest_knowledge_pack()
    print(f"      Knowledge vectors: {stats.get('vector_count', stats.get('vectors_indexed', 0))}")

    db = SessionLocal()
    try:
        case = resolve_case(db, case_number)
        print(f"\n[3/5] Starting investigation for {case.case_number} - {case.title}")
        reset_workflow(db, case)
        started = start_investigation(db, case)
        print(f"      Status: {started['status']}")
        print(f"      Current node: {started['current_node']}")

        review = started.get("review_payload") or {}
        print("\n[4/5] Analyst review packet")
        if review:
            summary = review.get("evidence_summary", {}).get("summary_text", "")
            print(f"      Summary: {summary[:300]}")
            print(f"      Findings awaiting review: {len(review.get('findings', []))}")
            print(f"      Policy citations: {len(review.get('citations', []))}")
        else:
            print("      Workflow did not reach the analyst gate.")
            executions = started.get("state", {}).get("node_executions", [])
            if executions:
                last = executions[-1]
                print(f"      Failed node: {last.get('node_name')}")
                print(f"      Error: {last.get('error_message')}")
            return

        decision_payload = {
            "decision": "APPROVE",
            "rationale": (
                "The evidence packet was reviewed and the documented findings "
                "are supported by the supplied transaction and policy evidence."
            ),
            "analyst_id": "analyst_01",
        }
        print("\n[5/5] Submitting analyst decision: APPROVE")
        result = submit_decision(db, case, **decision_payload)
        print(f"      Status: {result['status']}")
        print(f"      Current node: {result['current_node']}")

        report = result.get("state", {}).get("final_report", {})
        print("\n" + "=" * 72)
        print("FINAL NARRATIVE")
        print("=" * 72)
        print(report.get("narrative_text", "(no narrative generated)"))
        print("\nFACTS:")
        for item in report.get("facts", []):
            print(f"  - {item}")
        print("\nINDICATORS:")
        for item in report.get("indicators", []):
            print(f"  - {item}")
        print("\nHYPOTHESES:")
        for item in report.get("hypotheses", []):
            print(f"  - {item}")
        print("\nANALYST DECISION:")
        print(f"  {report.get('analyst_decision_summary', '')}")
        print("\nCITATIONS:")
        for citation in report.get("citations", []):
            print(f"  - {json.dumps(citation, default=str)}")

        nodes = [
            execution["node_name"]
            for execution in result.get("state", {}).get("node_executions", [])
        ]
        print("\nEXECUTED NODES:")
        print("  " + " -> ".join(nodes))
        print("\nDEMO COMPLETE - all data is synthetic and no real person is implicated.")
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
