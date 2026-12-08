"""Validate synthetic data: check counts, relationships, and patterns."""

import csv
import os
from collections import Counter
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))


def read_csv(name):
    path = os.path.join(DATA_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# Load all CSVs
alerts = read_csv("alerts.csv")
customers = read_csv("customers.csv")
transactions = read_csv("transactions.csv")

print("=" * 60)
print("SYNTHETIC DATA VALIDATION REPORT")
print("=" * 60)

# Counts
print("\n[COUNTS]")
print(f"  Alerts:       {len(alerts)}  (required: 5)")
print(f"  Customers:    {len(customers)}  (required: >=50)")
print(f"  Transactions: {len(transactions)}  (required: >=300)")

assert len(alerts) == 5, "Need exactly 5 alerts"
assert len(customers) >= 50, f"Need >=50 customers, got {len(customers)}"
assert len(transactions) >= 300, f"Need >=300 transactions, got {len(transactions)}"

# Case coverage
case_ids = set(a["case_id"] for a in alerts)
print(f"\n[CASES] {sorted(case_ids)}")
assert case_ids == {"CASE-001", "CASE-002", "CASE-003", "CASE-004", "CASE-005"}

# Customers per case
print("\n[CUSTOMERS PER CASE]")
for case_id in sorted(case_ids):
    case_custs = [c for c in customers if case_id in c["cases"]]
    print(f"  {case_id}: {len(case_custs)} customers")
    assert case_custs, f"No customers linked to {case_id}"

# Transactions per case
print("\n[TRANSACTIONS PER CASE]")
for case_id in sorted(case_ids):
    case_txns = [t for t in transactions if t["case_id"] == case_id]
    suspicious = [t for t in case_txns if t["is_suspicious"] == "1"]
    total_amt = sum(float(t["amount"]) for t in case_txns)
    print(f"  {case_id}: {len(case_txns)} txns ({len(suspicious)} suspicious), ${total_amt:,.2f}")
    assert case_txns, f"No transactions for {case_id}"
    assert suspicious, f"No suspicious transactions for {case_id}"

# Referential integrity
print("\n[REFERENTIAL INTEGRITY]")
customer_ids_in_csv = set(c["customer_id"] for c in customers)
txn_customer_ids = set(t["customer_id"] for t in transactions)
missing = txn_customer_ids - customer_ids_in_csv
assert not missing, f"Transaction customer IDs missing from customers.csv: {missing}"
print(f"  OK: All {len(txn_customer_ids)} customer IDs in transactions exist in customers.csv")

alert_customer_ids = set()
for a in alerts:
    ids = [c.strip() for c in a["customer_ids"].split(";") if c.strip()]
    alert_customer_ids.update(ids)
    for cid in ids:
        linked = [c for c in customers if c["customer_id"] == cid]
        assert linked, f"Alert {a['alert_id']} references unknown customer {cid}"
        assert a["case_id"] in linked[0]["cases"], (
            f"Alert {a['alert_id']} links {cid} to {a['case_id']}, "
            f"but customers.csv lists {linked[0]['cases']}"
        )
print(f"  OK: All {len(alert_customer_ids)} alert customer IDs exist and match case links")

for t in transactions:
    linked = [c for c in customers if c["customer_id"] == t["customer_id"]]
    assert linked, f"Transaction {t['transaction_id']} references unknown customer"
    assert t["case_id"] in linked[0]["cases"], (
        f"Transaction {t['transaction_id']} case {t['case_id']} does not match "
        f"customer {t['customer_id']} links"
    )
print("  OK: Every transaction case matches its customer's case links")

# Uniqueness and field validity
print("\n[UNIQUENESS AND FIELD VALIDITY]")
for label, rows, key in (
    ("alert_id", alerts, "alert_id"),
    ("customer_id", customers, "customer_id"),
    ("transaction_id", transactions, "transaction_id"),
):
    duplicates = [value for value, count in Counter(r[key] for r in rows).items() if count > 1]
    assert not duplicates, f"Duplicate {label} values: {duplicates}"
    print(f"  OK: {len(rows)} unique {label} values")

for t in transactions:
    assert float(t["amount"]) > 0, f"Non-positive amount in {t['transaction_id']}"
    assert t["is_suspicious"] in ("0", "1"), f"Invalid is_suspicious in {t['transaction_id']}"
    datetime.strptime(t["transaction_date"], "%Y-%m-%d %H:%M:%S")
for a in alerts:
    datetime.strptime(a["alert_timestamp"], "%Y-%m-%d %H:%M:%S")
for c in customers:
    datetime.strptime(c["account_open_date"], "%Y-%m-%d")
    assert c["pep_status"] in ("0", "1")
    assert c["sanctions_flag"] in ("0", "1")
print("  OK: Amounts, flags, and dates are valid")

print(f"\n{'=' * 60}")
print("ALL VALIDATIONS PASSED")
print(f"{'=' * 60}")
