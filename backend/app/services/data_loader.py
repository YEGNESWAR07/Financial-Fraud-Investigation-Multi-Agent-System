"""
Synthetic data loader - reads CSVs and populates the database.

Usage:
    python -m app.services.data_loader

Loads alerts.csv, customers.csv, and transactions.csv into the SQLite database,
creating FraudCase records and linking all entities.
"""

import csv
import os
from datetime import datetime

from app.database.connection import SessionLocal, create_all_tables
from app.models.models import (
    FraudCase, Alert, Customer, Transaction,
)
from app.utils.helpers import get_logger

logger = get_logger(__name__)

SYNTHETIC_DATA_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "synthetic_data"
)


def parse_datetime(dt_str: str) -> datetime:
    """Parse datetime from CSV string."""
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(dt_str, fmt)
        except ValueError:
            continue
    raise ValueError(f"Cannot parse datetime: {dt_str}")


def load_synthetic_data():
    """Load all synthetic CSV data into the database."""
    create_all_tables()
    db = SessionLocal()

    try:
        # Check if data already loaded
        existing = db.query(FraudCase).first()
        if existing:
            logger.info("Synthetic data already loaded. Skipping.")
            return

        # ----- Define cases -----
        case_definitions = {
            "CASE-001": {
                "title": "Structuring - Marcus J. Whitfield",
                "description": (
                    "Investigation into suspected structuring activity. Customer CUST-001 "
                    "made multiple cash deposits below the $10,000 CTR threshold across "
                    "different branches over a 21-day period. Family members also involved."
                ),
                "priority": "HIGH",
            },
            "CASE-002": {
                "title": "Money Mule Activity - Alexei Petrov Network",
                "description": (
                    "Investigation into suspected money mule network. Multiple recently opened "
                    "accounts receiving inbound wires from unrelated senders and rapidly "
                    "forwarding funds to overseas beneficiaries."
                ),
                "priority": "HIGH",
            },
            "CASE-003": {
                "title": "Rapid Movement of Funds - Global Trade Dynamics",
                "description": (
                    "Investigation into rapid fund movement through corporate account. "
                    "Large inflows from shell-like entities with 92% of funds transferred "
                    "out within 48 hours to offshore banks. No trade documentation on file."
                ),
                "priority": "CRITICAL",
            },
            "CASE-004": {
                "title": "Suspicious International Transfers - Hassan Al-Farsi",
                "description": (
                    "Investigation into suspicious international wire transfers to high-risk "
                    "jurisdictions. PEP-linked individual with transfers routed through "
                    "trading company. Counter-party has sanctions advisory flag."
                ),
                "priority": "HIGH",
            },
            "CASE-005": {
                "title": "Synthetic Identity Fraud - Jordan M. Calloway",
                "description": (
                    "Investigation into suspected synthetic identity fraud. Customer shows "
                    "thin credit file with rapid credit line increases, SSN with no prior "
                    "history, and linked accounts exhibiting coordinated bust-out behavior."
                ),
                "priority": "HIGH",
            },
        }

        # Create FraudCase records
        cases = {}
        for case_number, defn in case_definitions.items():
            case = FraudCase(
                case_number=case_number,
                title=defn["title"],
                description=defn["description"],
                status="INITIATED",
                priority=defn["priority"],
                workflow_status="PENDING",
            )
            db.add(case)
            db.flush()
            cases[case_number] = case
        logger.info("Created %d fraud cases.", len(cases))

        # ----- Load customers -----
        customers_path = os.path.join(SYNTHETIC_DATA_DIR, "customers.csv")
        customer_map = {}  # customer_id -> Customer ORM object
        with open(customers_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                linked_cases = [c.strip() for c in row["cases"].split(";") if c.strip()]
                for case_id in linked_cases:
                    if case_id not in cases:
                        continue
                    customer = Customer(
                        case_id=cases[case_id].id,
                        customer_id=row["customer_id"],
                        name=row["name"],
                        risk_rating=row["risk_rating"],
                        account_open_date=parse_datetime(row["account_open_date"]),
                        country=row["country"],
                        customer_type=row["customer_type"],
                        pep_status=int(row["pep_status"]),
                        sanctions_flag=int(row["sanctions_flag"]),
                        profile_data={
                            "occupation": row["occupation"],
                            "annual_income": float(row["annual_income"]),
                            "account_number": row["account_number"],
                            "branch": row["branch"],
                        },
                    )
                    db.add(customer)
                    db.flush()
                    customer_map[(row["customer_id"], case_id)] = customer
        logger.info("Loaded %d customer records.", len(customer_map))

        # ----- Load alerts -----
        alerts_path = os.path.join(SYNTHETIC_DATA_DIR, "alerts.csv")
        alert_count = 0
        with open(alerts_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                case_id = row["case_id"]
                if case_id not in cases:
                    continue
                alert = Alert(
                    case_id=cases[case_id].id,
                    alert_id=row["alert_id"],
                    alert_type=row["alert_type"],
                    trigger_reason=row["trigger_reason"],
                    severity=row["severity"],
                    source_system=row["source_system"],
                    alert_timestamp=parse_datetime(row["alert_timestamp"]),
                    raw_data={
                        "customer_ids": row["customer_ids"].split(";"),
                    },
                )
                db.add(alert)
                alert_count += 1
        logger.info("Loaded %d alerts.", alert_count)

        # ----- Load transactions -----
        txn_path = os.path.join(SYNTHETIC_DATA_DIR, "transactions.csv")
        txn_count = 0
        with open(txn_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                case_id = row["case_id"]
                cust_id = row["customer_id"]
                if case_id not in cases:
                    continue
                # Find the customer ORM record
                customer_key = (cust_id, case_id)
                if customer_key not in customer_map:
                    logger.warning(
                        "Customer %s not found for case %s, skipping txn %s",
                        cust_id, case_id, row["transaction_id"],
                    )
                    continue
                customer_orm = customer_map[customer_key]
                txn = Transaction(
                    case_id=cases[case_id].id,
                    customer_id=customer_orm.id,
                    transaction_id=row["transaction_id"],
                    transaction_date=parse_datetime(row["transaction_date"]),
                    amount=float(row["amount"]),
                    currency=row["currency"],
                    transaction_type=row["transaction_type"],
                    channel=row["channel"],
                    counterparty=row.get("counterparty", ""),
                    counterparty_country=row.get("counterparty_country", ""),
                    description=row.get("description", ""),
                    is_suspicious=int(row.get("is_suspicious", 0)),
                )
                db.add(txn)
                txn_count += 1

        logger.info("Loaded %d transactions.", txn_count)

        db.commit()
        logger.info("All synthetic data loaded successfully.")

    except Exception as e:
        db.rollback()
        logger.error("Failed to load synthetic data: %s", e)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    load_synthetic_data()
