"""Validated CSV upload helpers for case data.

Uploads are restricted to the four supported ASCII CSV formats used by the
workflow. Alerts and transactions are keyed by their case and natural
identifier, so an identifier cannot be reassigned to another case. Repeated
uploads of unchanged rows are counted as skipped; changed rows are updated.
"""

from __future__ import annotations

import csv
import io
import math
import os
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import Alert, Customer, FraudCase, Transaction
from app.services.data_loader import parse_datetime
from app.utils.config import PROJECT_ROOT

CSV_SCHEMAS: dict[str, tuple[str, ...]] = {
    "cases": ("case_id", "title", "description", "priority"),
    "customers": (
        "customer_id", "name", "risk_rating", "account_open_date", "country",
        "customer_type", "pep_status", "sanctions_flag", "occupation",
        "annual_income", "account_number", "branch", "cases",
    ),
    "alerts": (
        "alert_id", "case_id", "alert_type", "severity", "trigger_reason",
        "source_system", "alert_timestamp", "customer_ids",
    ),
    "transactions": (
        "transaction_id", "case_id", "customer_id", "transaction_date", "amount",
        "currency", "transaction_type", "channel", "counterparty",
        "counterparty_country", "description", "is_suspicious",
    ),
}

UPLOAD_DIR = os.path.join(PROJECT_ROOT, "synthetic_data", "uploads")
MAX_CSV_BYTES = 10 * 1024 * 1024
VALID_PRIORITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
VALID_RATINGS = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
VALID_SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


def safe_csv_filename(filename: str | None) -> str:
    """Return a plain ASCII base name or reject the upload."""
    name = os.path.basename(filename or "")
    if not name or not re.fullmatch(r"[A-Za-z0-9._-]+", name):
        raise ValueError("Use a plain ASCII file name with letters, numbers, dots, dashes, or underscores.")
    if not name.lower().endswith(".csv"):
        raise ValueError("Only .csv files are accepted on the Cases page.")
    return name


def _require(row: dict[str, str], key: str, line: int) -> str:
    value = row.get(key, "").strip()
    if not value:
        raise ValueError(f"Row {line}: '{key}' is required.")
    return value


def _optional(row: dict[str, str], key: str, default: str = "") -> str:
    return row.get(key, "").strip() or default


def _flag(row: dict[str, str], key: str, line: int, default: int = 0) -> int:
    raw = _optional(row, key, str(default))
    try:
        value = int(float(raw))
    except ValueError as exc:
        raise ValueError(f"Row {line}: '{key}' must be 0 or 1.") from exc
    if value not in (0, 1):
        raise ValueError(f"Row {line}: '{key}' must be 0 or 1.")
    return value


def _number(row: dict[str, str], key: str, line: int, default: float = 0.0) -> float:
    raw = _optional(row, key, str(default))
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Row {line}: '{key}' must be a number.") from exc
    if not math.isfinite(value):
        raise ValueError(f"Row {line}: '{key}' must be a finite number.")
    return value


def _date(row: dict[str, str], key: str, line: int, required: bool = False) -> datetime | None:
    raw = row.get(key, "").strip()
    if not raw:
        if required:
            raise ValueError(f"Row {line}: '{key}' is required.")
        return None
    try:
        return parse_datetime(raw)
    except ValueError as exc:
        raise ValueError(f"Row {line}: '{key}' has an unsupported date format.") from exc


def _normalize_row(dataset: str, row: dict[str, str], line: int) -> dict[str, Any]:
    if dataset == "cases":
        case_id = _require(row, "case_id", line)
        priority = _optional(row, "priority", "MEDIUM").upper()
        if priority not in VALID_PRIORITIES:
            raise ValueError(f"Row {line}: 'priority' must be LOW, MEDIUM, HIGH, or CRITICAL.")
        return {
            "case_id": case_id,
            "title": _optional(row, "title", f"Uploaded case {case_id}"),
            "description": _optional(row, "description", "Created from uploaded CSV data."),
            "priority": priority,
        }

    if dataset == "customers":
        customer_id = _require(row, "customer_id", line)
        rating = _optional(row, "risk_rating", "MEDIUM").upper()
        if rating not in VALID_RATINGS:
            raise ValueError(f"Row {line}: 'risk_rating' must be LOW, MEDIUM, HIGH, or CRITICAL.")
        case_ids = [
            value.strip()
            for value in _require(row, "cases", line).split(";")
            if value.strip()
        ]
        if not case_ids:
            raise ValueError(f"Row {line}: 'cases' must list at least one case_id.")
        return {
            "customer_id": customer_id,
            "name": _require(row, "name", line),
            "risk_rating": rating,
            "account_open_date": _date(row, "account_open_date", line),
            "country": _optional(row, "country"),
            "customer_type": _optional(row, "customer_type", "Individual"),
            "pep_status": _flag(row, "pep_status", line),
            "sanctions_flag": _flag(row, "sanctions_flag", line),
            "profile_data": {
                "occupation": _optional(row, "occupation"),
                "annual_income": _number(row, "annual_income", line),
                "account_number": _optional(row, "account_number"),
                "branch": _optional(row, "branch"),
            },
            "case_ids": case_ids,
        }

    if dataset == "alerts":
        severity = _optional(row, "severity", "MEDIUM").upper()
        if severity not in VALID_SEVERITIES:
            raise ValueError(f"Row {line}: 'severity' must be LOW, MEDIUM, HIGH, or CRITICAL.")
        return {
            "alert_id": _require(row, "alert_id", line),
            "case_id": _require(row, "case_id", line),
            "alert_type": _require(row, "alert_type", line),
            "severity": severity,
            "trigger_reason": _require(row, "trigger_reason", line),
            "source_system": _optional(row, "source_system", "CSV Upload"),
            "alert_timestamp": _date(row, "alert_timestamp", line, required=True),
            "customer_ids": [
                value.strip()
                for value in row.get("customer_ids", "").split(";")
                if value.strip()
            ],
        }

    return {
        "transaction_id": _require(row, "transaction_id", line),
        "case_id": _require(row, "case_id", line),
        "customer_id": _require(row, "customer_id", line),
        "transaction_date": _date(row, "transaction_date", line, required=True),
        "amount": _number(row, "amount", line),
        "currency": _optional(row, "currency", "USD"),
        "transaction_type": _require(row, "transaction_type", line),
        "channel": _optional(row, "channel"),
        "counterparty": _optional(row, "counterparty"),
        "counterparty_country": _optional(row, "counterparty_country"),
        "description": _optional(row, "description"),
        "is_suspicious": _flag(row, "is_suspicious", line),
    }


def parse_csv_upload(content: str, filename: str) -> tuple[str, list[dict[str, Any]]]:
    """Identify the CSV type and return normalized rows."""
    reader = csv.DictReader(io.StringIO(content))
    headers = [(name or "").strip() for name in (reader.fieldnames or [])]
    if not headers:
        raise ValueError("The CSV has no header row.")

    matches = [
        dataset
        for dataset, required in CSV_SCHEMAS.items()
        if set(required).issubset(headers)
    ]
    if len(matches) != 1:
        raise ValueError(
            "CSV headers do not match one supported format. Accepted datasets: "
            + ", ".join(sorted(CSV_SCHEMAS))
            + "."
        )
    dataset = matches[0]

    rows: list[dict[str, Any]] = []
    for row in reader:
        if not any((value or "").strip() for value in row.values() if value is not None):
            continue
        clean: dict[str, str] = {}
        for key, value in row.items():
            if key is None:
                continue
            text = "" if value is None else str(value).strip()
            if not text.isascii():
                raise ValueError(f"Row {reader.line_num}: only ASCII text is supported.")
            clean[key.strip()] = text
        rows.append(_normalize_row(dataset, clean, reader.line_num))

    if not rows:
        raise ValueError("The CSV contains no data rows.")
    return dataset, rows


def _ensure_case(
    db: Session,
    case_number: str,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
) -> tuple[FraudCase, bool]:
    case = db.query(FraudCase).filter(FraudCase.case_number == case_number).first()
    if case is not None:
        if title:
            case.title = title
        if description:
            case.description = description
        if priority:
            case.priority = priority
        return case, False
    case = FraudCase(
        case_number=case_number,
        title=title or f"Uploaded case {case_number}",
        description=description or "Created from uploaded CSV data.",
        status="INITIATED",
        priority=priority or "MEDIUM",
        workflow_status="PENDING",
    )
    db.add(case)
    db.flush()
    return case, True


def _apply_values(instance: Any, values: dict[str, Any]) -> str:
    """Set values on an existing row and report whether anything changed."""
    changed = any(getattr(instance, key) != value for key, value in values.items())
    for key, value in values.items():
        setattr(instance, key, value)
    return "updated" if changed else "skipped"


def _case_number(db: Session, case_id: str) -> str:
    case = db.query(FraudCase).filter(FraudCase.id == case_id).first()
    return case.case_number if case is not None else case_id


def apply_csv_upload(db: Session, dataset: str, rows: list[dict[str, Any]]) -> dict[str, int]:
    """Upsert normalized rows and return per-dataset change counts."""
    counts = {"inserted": 0, "updated": 0, "skipped": 0}

    for row in rows:
        if dataset == "cases":
            case = db.query(FraudCase).filter(FraudCase.case_number == row["case_id"]).first()
            before = None if case is None else (case.title, case.description, case.priority)
            case, created = _ensure_case(
                db, row["case_id"], row["title"], row["description"], row["priority"]
            )
            if created:
                counts["inserted"] += 1
            elif before != (case.title, case.description, case.priority):
                counts["updated"] += 1
            else:
                counts["skipped"] += 1
            continue

        if dataset == "customers":
            for case_number in row["case_ids"]:
                case, _ = _ensure_case(db, case_number)
                customer = (
                    db.query(Customer)
                    .filter(Customer.case_id == case.id, Customer.customer_id == row["customer_id"])
                    .first()
                )
                values = {
                    "name": row["name"],
                    "risk_rating": row["risk_rating"],
                    "account_open_date": row["account_open_date"],
                    "country": row["country"],
                    "customer_type": row["customer_type"],
                    "pep_status": row["pep_status"],
                    "sanctions_flag": row["sanctions_flag"],
                    "profile_data": row["profile_data"],
                }
                if customer is None:
                    db.add(Customer(case_id=case.id, customer_id=row["customer_id"], **values))
                    counts["inserted"] += 1
                else:
                    counts[_apply_values(customer, values)] += 1
                db.flush()
            continue

        if dataset == "alerts":
            case, _ = _ensure_case(db, row["case_id"])
            existing = db.query(Alert).filter(Alert.alert_id == row["alert_id"]).first()
            if existing is not None and existing.case_id != case.id:
                raise ValueError(
                    f"Alert '{row['alert_id']}' belongs to case "
                    f"'{_case_number(db, existing.case_id)}' and cannot be reused "
                    f"for case '{row['case_id']}'."
                )
            alert = (
                db.query(Alert)
                .filter(Alert.case_id == case.id, Alert.alert_id == row["alert_id"])
                .first()
            )
            values = {
                "case_id": case.id,
                "alert_type": row["alert_type"],
                "severity": row["severity"],
                "trigger_reason": row["trigger_reason"],
                "source_system": row["source_system"],
                "alert_timestamp": row["alert_timestamp"],
                "raw_data": {"customer_ids": row["customer_ids"]},
            }
            if alert is None:
                db.add(Alert(alert_id=row["alert_id"], **values))
                counts["inserted"] += 1
            else:
                counts[_apply_values(alert, values)] += 1
            db.flush()
            continue

        case, _ = _ensure_case(db, row["case_id"])
        existing = (
            db.query(Transaction)
            .filter(Transaction.transaction_id == row["transaction_id"])
            .first()
        )
        if existing is not None and existing.case_id != case.id:
            raise ValueError(
                f"Transaction '{row['transaction_id']}' belongs to case "
                f"'{_case_number(db, existing.case_id)}' and cannot be reused "
                f"for case '{row['case_id']}'."
            )
        customer = (
            db.query(Customer)
            .filter(Customer.case_id == case.id, Customer.customer_id == row["customer_id"])
            .first()
        )
        if customer is None:
            raise ValueError(
                f"Customer '{row['customer_id']}' does not exist for case "
                f"'{row['case_id']}'. Upload customers before transactions."
            )
        transaction = (
            db.query(Transaction)
            .filter(
                Transaction.case_id == case.id,
                Transaction.transaction_id == row["transaction_id"],
            )
            .first()
        )
        values = {
            "case_id": case.id,
            "customer_id": customer.id,
            "transaction_date": row["transaction_date"],
            "amount": row["amount"],
            "currency": row["currency"],
            "transaction_type": row["transaction_type"],
            "channel": row["channel"],
            "counterparty": row["counterparty"],
            "counterparty_country": row["counterparty_country"],
            "description": row["description"],
            "is_suspicious": row["is_suspicious"],
        }
        if transaction is None:
            db.add(Transaction(transaction_id=row["transaction_id"], **values))
            counts["inserted"] += 1
        else:
            counts[_apply_values(transaction, values)] += 1
        db.flush()

    return counts


def persist_uploaded_csv(content: str, filename: str) -> str:
    """Keep an ASCII copy of the accepted upload for audit purposes."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    target = os.path.join(UPLOAD_DIR, f"{stamp}_{filename}")
    with open(target, "w", encoding="ascii", newline="") as handle:
        handle.write(content)
    return target
