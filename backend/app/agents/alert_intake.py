"""Alert Intake Node: validate input and initialize shared state."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.agents.node_utils import finalize_node
from app.utils.helpers import utc_now

REQUIRED_ALERT_FIELDS = {"alert_id", "alert_type", "trigger_reason", "alert_timestamp"}
REQUIRED_TXN_FIELDS = {"transaction_id", "customer_id", "transaction_date", "amount"}


def _validate(case_input: dict[str, Any]) -> str | None:
    alert = case_input.get("alert") or {}
    if not isinstance(alert, dict):
        return "Alert data must be an object"
    missing = REQUIRED_ALERT_FIELDS - set(alert)
    if missing:
        return f"Alert missing required fields: {sorted(missing)}"

    customers = case_input.get("customers") or []
    transactions = case_input.get("transactions") or []
    if not isinstance(customers, list) or not customers:
        return "At least one customer is required"
    if not isinstance(transactions, list) or not transactions:
        return "At least one transaction is required"

    try:
        datetime.fromisoformat(str(alert["alert_timestamp"]).replace("Z", "+00:00"))
    except ValueError:
        return "alert_timestamp is not a valid ISO datetime"

    for txn in transactions:
        if not isinstance(txn, dict):
            return "Each transaction must be an object"
        missing_txn = REQUIRED_TXN_FIELDS - set(txn)
        if missing_txn:
            return f"Transaction missing fields: {sorted(missing_txn)}"
        try:
            float(txn["amount"])
        except (TypeError, ValueError):
            return f"Invalid amount in transaction {txn.get('transaction_id')}"
        try:
            datetime.fromisoformat(str(txn["transaction_date"]).replace("Z", "+00:00"))
        except ValueError:
            return f"Invalid transaction_date in transaction {txn.get('transaction_id')}"

    return None


def alert_intake_node(state: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    case_input = state.get("case_input") or {}
    error = _validate(case_input)

    if error:
        return finalize_node(
            state,
            node_name="alert_intake",
            started_at=started,
            routing_decision="error_path",
            status="FAILED",
            validation_result="INVALID_INPUT",
            error_message=error,
            workflow_status="ERROR",
        )

    alert = dict(case_input["alert"])
    return finalize_node(
        state,
        node_name="alert_intake",
        started_at=started,
        routing_decision="entity_resolution",
        validation_result="VALID_INPUT",
        workflow_status="RUNNING",
        alert_data=alert,
        error_message=None,
    )
