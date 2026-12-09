"""
Case service - database <-> LangGraph state conversion and persistence.

The LangGraph workflow is deliberately storage-agnostic. This module builds
the ``case_input`` dictionary the graph expects from persisted case data and
writes every node output back to the audit tables so the UI can display the
full investigation trail.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.models import (
    AgentFinding,
    AnalystDecision,
    CaseNarrative,
    EvidenceSummary,
    FraudCase,
    NodeExecution,
    PolicySource,
    RetrievedEvidence,
    User,
)
from app.utils.helpers import get_logger

logger = get_logger(__name__)


def _uuid() -> str:
    return str(uuid.uuid4())


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def _parse(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _json_safe(value: Any) -> Any:
    """Recursively convert values into JSON-serializable structures."""
    if isinstance(value, dict):
        return {
            str(k): _json_safe(v)
            for k, v in value.items()
            if k != "__interrupt__" and not str(k).startswith("_")
        }
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def get_case(db: Session, identifier: str) -> FraudCase | None:
    """Look up a case by internal UUID or by human-readable case number."""
    return (
        db.query(FraudCase)
        .filter(or_(FraudCase.id == identifier, FraudCase.case_number == identifier))
        .first()
    )


def build_case_input(db: Session, case: FraudCase) -> dict[str, Any]:
    """Build the typed input consumed by the alert_intake node."""
    alert = case.alerts[0] if case.alerts else None
    alert_dict: dict[str, Any] = {}
    if alert is not None:
        raw_data = alert.raw_data or {}
        alert_dict = {
            "alert_id": alert.alert_id,
            "alert_type": alert.alert_type,
            "trigger_reason": alert.trigger_reason,
            "severity": alert.severity,
            "source_system": alert.source_system,
            "alert_timestamp": _iso(alert.alert_timestamp),
            "customer_ids": list(raw_data.get("customer_ids", [])),
        }
    else:
        alert_dict = {
            "alert_id": f"ALT-{case.case_number}",
            "alert_type": "Suspicious Activity",
            "trigger_reason": case.description or "No alert record supplied",
            "severity": case.priority,
            "source_system": "manual",
            "alert_timestamp": _iso(case.created_at) or datetime.now(timezone.utc).isoformat(),
            "customer_ids": [],
        }

    customers = []
    for customer in case.customers:
        profile = customer.profile_data or {}
        customers.append({
            "customer_id": customer.customer_id,
            "name": customer.name,
            "risk_rating": customer.risk_rating,
            "country": customer.country,
            "customer_type": customer.customer_type,
            "pep_status": customer.pep_status,
            "sanctions_flag": customer.sanctions_flag,
            "account_open_date": _iso(customer.account_open_date),
            "account_number": profile.get("account_number", ""),
            "occupation": profile.get("occupation", ""),
            "annual_income": profile.get("annual_income", 0),
            "branch": profile.get("branch", ""),
        })

    transactions = []
    for txn in case.transactions:
        transactions.append({
            "transaction_id": txn.transaction_id,
            "customer_id": next(
                (c.customer_id for c in case.customers if c.id == txn.customer_id),
                txn.customer_id,
            ),
            "transaction_date": _iso(txn.transaction_date),
            "amount": txn.amount,
            "currency": txn.currency,
            "transaction_type": txn.transaction_type,
            "channel": txn.channel,
            "counterparty": txn.counterparty,
            "counterparty_country": txn.counterparty_country,
            "description": txn.description,
            "is_suspicious": txn.is_suspicious,
        })

    return {
        "case_id": case.id,
        "case_number": case.case_number,
        "title": case.title,
        "alert": alert_dict,
        "customers": customers,
        "transactions": sorted(
            transactions, key=lambda t: t.get("transaction_date") or ""
        ),
    }


def persist_state(db: Session, case: FraudCase, state: dict[str, Any]) -> None:
    """Replace derived audit records with the latest full workflow state."""
    case.workflow_status = state.get("workflow_status", case.workflow_status)
    case.current_node = state.get("current_node", case.current_node)
    case.state_snapshot = _json_safe(state)

    # Snapshot-derived rows are rebuilt from the cumulative state. Node audit
    # rows are excluded: a REQUEST_MORE_EVIDENCE pass must keep every earlier
    # execution as a separate, auditable attempt.
    for model in (
        RetrievedEvidence,
        AgentFinding,
        EvidenceSummary,
        CaseNarrative,
    ):
        db.query(model).filter(model.case_id == case.id).delete()

    policy_source_ids = {
        row.document_name: row.id
        for row in db.query(PolicySource).all()
        if row.document_name
    }

    for item in state.get("retrieved_evidence", []):
        source_name = str(
            item.get("source_document") or item.get("source") or "unknown"
        )
        source_type = str(item.get("source_type") or "LOCAL").upper()
        db.add(RetrievedEvidence(
            id=_uuid(),
            case_id=case.id,
            policy_source_id=(
                policy_source_ids.get(source_name) if source_type == "LOCAL" else None
            ),
            chunk_id=item.get("chunk_id", ""),
            content=item.get("content", ""),
            source_document=source_name,
            source_type=source_type,
            source_url=item.get("source_url"),
            page_number=int(item.get("page_number", 0) or 0),
            similarity_score=float(item.get("score", 0.0) or 0.0),
            query_text=item.get("query_text", ""),
            retrieval_node="policy_retrieval",
        ))

    for item in state.get("findings", []):
        db.add(AgentFinding(
            id=_uuid(),
            case_id=case.id,
            agent_name=item.get("agent_name", "unknown"),
            finding_type=item.get("finding_type", "HYPOTHESIS"),
            finding_text=item.get("statement", ""),
            evidence_references=item.get("evidence_refs", []),
            confidence_level=item.get("confidence", "MEDIUM"),
            verification_status=item.get("verification_status", "PENDING"),
            verification_notes=item.get("verification_notes", ""),
        ))

    for item in state.get("node_executions", []):
        started_at = _parse(item.get("started_at")) or datetime.now(timezone.utc)
        row = (
            db.query(NodeExecution)
            .filter(
                NodeExecution.case_id == case.id,
                NodeExecution.node_name == item.get("node_name", "unknown"),
                NodeExecution.started_at == started_at,
            )
            .first()
        )
        if row is None:
            row = NodeExecution(
                id=_uuid(), case_id=case.id, started_at=started_at
            )
            db.add(row)
        row.node_name = item.get("node_name", "unknown")
        row.status = item.get("status", "COMPLETED")
        row.started_at = started_at
        row.completed_at = _parse(item.get("completed_at"))
        row.validation_result = item.get("validation_result")
        row.routing_decision = item.get("routing_decision")
        row.model_used = item.get("model_used")
        row.embedding_model_used = item.get("embedding_model_used")
        row.error_message = item.get("error_message")
        row.execution_metadata = item.get("execution_metadata", {})

    summary = state.get("evidence_summary")
    if summary:
        db.add(EvidenceSummary(
            id=_uuid(),
            case_id=case.id,
            summary_text=summary.get("summary_text", ""),
            verified_findings=summary.get("verified_finding_ids", []),
            policy_citations=state.get("citations", []),
            validation_outcomes=state.get("verification_results", []),
        ))

    for item in state.get("analyst_decision_history", []):
        decided_at = _parse(item.get("decided_at")) or datetime.now(timezone.utc)
        exists = (
            db.query(AnalystDecision)
            .filter(
                AnalystDecision.case_id == case.id,
                AnalystDecision.decision == item.get("decision"),
                AnalystDecision.decided_at == decided_at,
            )
            .first()
        )
        if not exists:
            analyst_ref = item.get("analyst_id")
            analyst = (
                db.query(User)
                .filter(
                    or_(User.id == analyst_ref, User.username == analyst_ref)
                )
                .first()
                if analyst_ref
                else None
            )
            db.add(AnalystDecision(
                id=_uuid(),
                case_id=case.id,
                analyst_id=analyst.id if analyst else None,
                decision=item.get("decision", "APPROVE"),
                rationale=item.get("rationale", ""),
                additional_notes=item.get("additional_notes", ""),
                decided_at=decided_at,
            ))

    report = state.get("final_report")
    if report:
        db.add(CaseNarrative(
            id=_uuid(),
            case_id=case.id,
            narrative_text=report.get("narrative_text", ""),
            facts=report.get("facts", []),
            indicators=report.get("indicators", []),
            hypotheses=report.get("hypotheses", []),
            analyst_decision_summary=report.get("analyst_decision_summary", ""),
            citations=report.get("citations", []),
        ))

    db.commit()
    logger.info(
        "Persisted state for %s (status=%s, node=%s)",
        case.case_number,
        case.workflow_status,
        case.current_node,
    )
