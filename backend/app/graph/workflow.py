"""
Predefined LangGraph workflow for the fraud investigation.

Mandatory sequence:
Alert Intake -> Entity Resolution -> Policy Retrieval -> Transaction Analysis ->
Pattern Analysis -> Verifier -> Evidence Summary -> Analyst Review -> Narrative.

Controlled routes:
- invalid input -> controlled error path (END with status ERROR)
- retrieval/model failure -> manual-review path (END with status MANUAL_REVIEW)
- Request More Evidence -> Policy Retrieval -> ... -> Analyst Review again

Checkpoints are stored in SQLite so an investigation paused at analyst review
can be resumed by a later process. The graph shape and interrupt are unchanged.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Any, Literal

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from app.agents.alert_intake import alert_intake_node
from app.agents.analyst_review import analyst_review_node
from app.agents.entity_resolution import entity_resolution_node
from app.agents.evidence_summary import evidence_summary_node
from app.agents.narrative import narrative_node
from app.agents.pattern_analysis import pattern_analysis_node
from app.agents.policy_retrieval import policy_retrieval_node
from app.agents.transaction_analysis import transaction_analysis_node
from app.agents.verifier import verifier_node
from app.graph.state import InvestigationState
from app.utils.config import BACKEND_DIR, CHECKPOINT_DB_PATH, DATABASE_URL

STOP_STATUSES = {"ERROR", "MANUAL_REVIEW"}


def checkpoint_db_path() -> str:
    """Resolve the SQLite file used for durable LangGraph checkpoints."""
    if CHECKPOINT_DB_PATH:
        return os.path.abspath(CHECKPOINT_DB_PATH)

    if DATABASE_URL.startswith("sqlite"):
        raw_path = (
            DATABASE_URL.split("///", 1)[-1]
            if "///" in DATABASE_URL
            else DATABASE_URL.split(":", 1)[1].lstrip("/")
        )
        if raw_path == ":memory:":
            return ":memory:"
        if not os.path.isabs(raw_path):
            raw_path = os.path.join(BACKEND_DIR, raw_path)
        base, ext = os.path.splitext(raw_path)
        return base + ".workflow_checkpoints" + (ext or ".db")

    return os.path.join(BACKEND_DIR, "workflow_checkpoints.db")


def _checkpoint_path() -> str:
    """Indirection kept so tests can point a rebuilt graph at another file."""
    return checkpoint_db_path()


def create_checkpointer() -> SqliteSaver:
    """Create a SQLite checkpointer for a compiled graph."""
    path = _checkpoint_path()
    if path != ":memory:":
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False, timeout=30)
    connection.execute("PRAGMA busy_timeout=5000")
    checkpointer = SqliteSaver(connection)
    checkpointer.setup()
    return checkpointer


def _route_to_end_or(state: dict[str, Any], next_node: str) -> str:
    return "end" if state.get("workflow_status") in STOP_STATUSES else next_node


def _after_analyst_review(
    state: dict[str, Any],
) -> Literal["policy_retrieval", "narrative", "end"]:
    if state.get("workflow_status") in STOP_STATUSES:
        return "end"
    decision = state.get("analyst_decision", {}).get("decision")
    if decision == "REQUEST_MORE_EVIDENCE":
        return "policy_retrieval"
    if decision in {"APPROVE", "REJECT"}:
        return "narrative"
    return "end"


def build_investigation_graph(compile: bool = True, saver=None):
    """Create the fixed investigation StateGraph."""
    builder = StateGraph(InvestigationState)

    builder.add_node("alert_intake", alert_intake_node)
    builder.add_node("entity_resolution", entity_resolution_node)
    builder.add_node("policy_retrieval", policy_retrieval_node)
    builder.add_node("transaction_analysis", transaction_analysis_node)
    builder.add_node("pattern_analysis", pattern_analysis_node)
    builder.add_node("verifier", verifier_node)
    builder.add_node("evidence_summary", evidence_summary_node)
    builder.add_node("analyst_review", analyst_review_node)
    builder.add_node("narrative", narrative_node)

    builder.add_edge(START, "alert_intake")
    builder.add_conditional_edges(
        "alert_intake",
        lambda s: _route_to_end_or(s, "entity_resolution"),
        {"entity_resolution": "entity_resolution", "end": END},
    )
    builder.add_conditional_edges(
        "entity_resolution",
        lambda s: _route_to_end_or(s, "policy_retrieval"),
        {"policy_retrieval": "policy_retrieval", "end": END},
    )
    builder.add_conditional_edges(
        "policy_retrieval",
        lambda s: _route_to_end_or(s, "transaction_analysis"),
        {"transaction_analysis": "transaction_analysis", "end": END},
    )
    builder.add_conditional_edges(
        "transaction_analysis",
        lambda s: _route_to_end_or(s, "pattern_analysis"),
        {"pattern_analysis": "pattern_analysis", "end": END},
    )
    builder.add_conditional_edges(
        "pattern_analysis",
        lambda s: _route_to_end_or(s, "verifier"),
        {"verifier": "verifier", "end": END},
    )
    builder.add_conditional_edges(
        "verifier",
        lambda s: _route_to_end_or(s, "evidence_summary"),
        {"evidence_summary": "evidence_summary", "end": END},
    )
    builder.add_conditional_edges(
        "evidence_summary",
        lambda s: _route_to_end_or(s, "analyst_review"),
        {"analyst_review": "analyst_review", "end": END},
    )
    builder.add_conditional_edges(
        "analyst_review",
        _after_analyst_review,
        {
            "policy_retrieval": "policy_retrieval",
            "narrative": "narrative",
            "end": END,
        },
    )
    builder.add_edge("narrative", END)

    if not compile:
        return builder
    return builder.compile(
        checkpointer=saver if saver is not None else create_checkpointer()
    )


checkpointer = create_checkpointer()
investigation_graph = build_investigation_graph(saver=checkpointer)

__all__ = [
    "STOP_STATUSES",
    "build_investigation_graph",
    "checkpoint_db_path",
    "checkpointer",
    "investigation_graph",
]
