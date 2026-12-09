"""
Migration tests for legacy databases with duplicate case-scoped ids.

The legacy schema below intentionally omits the composite unique constraints
and deliberately includes dependent tables whose id columns are not present in
the current ORM models. All work is done against an in-memory SQLite engine.
"""

import json

import pytest
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.pool import StaticPool

from app.database.init_db import (
    ensure_case_scoped_indexes,
    ensure_retrieved_evidence_source_columns,
)


LEGACY_DDL = (
    """
    CREATE TABLE fraud_cases (
        id TEXT PRIMARY KEY,
        case_number TEXT NOT NULL,
        title TEXT NOT NULL,
        state_snapshot JSON,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE customers (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        customer_id TEXT NOT NULL,
        name TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE alerts (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        alert_id TEXT NOT NULL,
        alert_type TEXT NOT NULL,
        trigger_reason TEXT NOT NULL,
        severity TEXT NOT NULL,
        raw_data JSON,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE transactions (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
        transaction_id TEXT NOT NULL,
        amount REAL NOT NULL,
        raw_data JSON,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE evidence (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        alert_id TEXT REFERENCES alerts(id) ON DELETE CASCADE,
        content TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE findings (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        transaction_id TEXT REFERENCES transactions(id) ON DELETE CASCADE,
        evidence_refs JSON,
        supporting_fields JSON,
        finding_text TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE node_executions (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        alert_id TEXT REFERENCES alerts(id) ON DELETE CASCADE,
        transaction_id TEXT REFERENCES transactions(id) ON DELETE CASCADE,
        input_payload JSON,
        output_payload JSON,
        status TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE decisions (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        alert_id TEXT REFERENCES alerts(id) ON DELETE CASCADE,
        rationale TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE narratives (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        transaction_id TEXT REFERENCES transactions(id) ON DELETE CASCADE,
        facts JSON,
        indicators JSON,
        hypotheses JSON,
        narrative_text TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE case_state (
        id TEXT PRIMARY KEY,
        case_id TEXT NOT NULL REFERENCES fraud_cases(id) ON DELETE CASCADE,
        alert_id TEXT REFERENCES alerts(id) ON DELETE CASCADE,
        snapshot JSON,
        UNIQUE (case_id, alert_id)
    )
    """,
    """
    CREATE TABLE legacy_flags (
        id TEXT PRIMARY KEY,
        related_alert_id TEXT,
        business_alert_id TEXT,
        note TEXT
    )
    """,
)


@pytest.fixture()
def legacy_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as connection:
        for statement in LEGACY_DDL:
            connection.execute(text(statement))
        _seed_legacy_rows(connection)
    yield engine
    engine.dispose()


def _seed_legacy_rows(connection):
    connection.execute(text("""
        INSERT INTO fraud_cases (id, case_number, title, state_snapshot, created_at)
        VALUES (:id, :number, :title, :snapshot, :created_at)
    """), {
        "id": "case-1",
        "number": "CASE-LEGACY-1",
        "title": "Legacy case",
        "snapshot": json.dumps({
            "alert": {"id": "alert-duplicate-0001"},
            "transactions": ["txn-b-000000000001"],
            "note": "See alert-duplicate-0001 for details.",
        }),
        "created_at": "2026-01-01 00:00:00",
    })
    connection.execute(text("""
        INSERT INTO customers (id, case_id, customer_id, name)
        VALUES ('cust-1', 'case-1', 'CUST-001', 'Legacy customer')
    """))

    # The newer alert is inserted first to prove created_at decides the winner.
    for alert_id, natural_id, created_at in (
        ("alert-duplicate-0001", "ALT-001", "2026-02-02 10:00:00"),
        ("alert-canonical-0001", "ALT-001", "2026-01-01 10:00:00"),
        ("alert-distinct-0001", "ALT-002", "2026-01-03 10:00:00"),
    ):
        connection.execute(text("""
            INSERT INTO alerts
                (id, case_id, alert_id, alert_type, trigger_reason, severity,
                 raw_data, created_at)
            VALUES
                (:id, 'case-1', :alert_id, 'Structuring', 'Legacy alert',
                 'HIGH', :raw_data, :created_at)
        """), {
            "id": alert_id,
            "alert_id": natural_id,
            "raw_data": json.dumps({"alert_ref": "alert-duplicate-0001"}),
            "created_at": created_at,
        })

    # Equal timestamps: the lowest primary key wins.
    for transaction_id in ("txn-b-000000000001", "txn-a-000000000001"):
        connection.execute(text("""
            INSERT INTO transactions
                (id, case_id, customer_id, transaction_id, amount, raw_data, created_at)
            VALUES
                (:id, 'case-1', 'cust-1', 'TXN-001', 9500.0, :raw_data,
                 '2026-01-01 12:00:00')
        """), {
            "id": transaction_id,
            "raw_data": json.dumps({"source_txn": "txn-b-000000000001"}),
        })

    connection.execute(text("""
        INSERT INTO evidence (id, case_id, alert_id, content)
        VALUES ('ev-1', 'case-1', 'alert-duplicate-0001', 'Legacy evidence')
    """))
    connection.execute(text("""
        INSERT INTO findings
            (id, case_id, transaction_id, evidence_refs, supporting_fields, finding_text)
        VALUES
            ('f-1', 'case-1', 'txn-b-000000000001', :refs, :extra, 'Legacy finding')
    """), {
        "refs": json.dumps(["txn-b-000000000001"]),
        "extra": json.dumps({"source": "alert-duplicate-0001"}),
    })
    connection.execute(text("""
        INSERT INTO node_executions
            (id, case_id, alert_id, transaction_id, input_payload, output_payload, status)
        VALUES
            ('n-1', 'case-1', 'alert-duplicate-0001', 'txn-b-000000000001', :input_payload,
             :output_payload, 'COMPLETED')
    """), {
        "input_payload": json.dumps({"alert_id": "alert-duplicate-0001"}),
        "output_payload": json.dumps({"txn": "txn-b-000000000001"}),
    })
    connection.execute(text("""
        INSERT INTO decisions (id, case_id, alert_id, rationale)
        VALUES ('d-1', 'case-1', 'alert-duplicate-0001', 'Legacy decision')
    """))
    connection.execute(text("""
        INSERT INTO narratives
            (id, case_id, transaction_id, facts, indicators, hypotheses, narrative_text)
        VALUES
            ('nar-1', 'case-1', 'txn-b-000000000001', :facts, :indicators, :hypotheses,
             'Legacy narrative')
    """), {
        "facts": json.dumps(["txn-b-000000000001"]),
        "indicators": json.dumps([{"alert_ref": "alert-duplicate-0001"}]),
        "hypotheses": json.dumps([]),
    })
    connection.execute(text("""
        INSERT INTO case_state (id, case_id, alert_id, snapshot)
        VALUES
            ('cs-1', 'case-1', 'alert-canonical-0001', :snapshot),
            ('cs-2', 'case-1', 'alert-duplicate-0001', :duplicate_snapshot)
    """), {
        "snapshot": json.dumps({"ids": ["alert-duplicate-0001", "txn-b-000000000001"]}),
        "duplicate_snapshot": json.dumps({"ids": ["alert-duplicate-0001"]}),
    })
    connection.execute(text("""
        INSERT INTO legacy_flags
            (id, related_alert_id, business_alert_id, note)
        VALUES
            ('flag-1', 'alert-duplicate-0001', 'ALT-001',
             'Free text: alert-duplicate-0001 was merged into alert-canonical-0001.')
    """))


def _fetch(connection, statement, params=None):
    return [
        dict(row._mapping)
        for row in connection.execute(text(statement), params or {}).fetchall()
    ]


def _assert_migrated(engine):
    with engine.connect() as connection:
        alerts = _fetch(
            connection,
            "SELECT id FROM alerts WHERE alert_id = 'ALT-001' ORDER BY id",
        )
        assert alerts == [{"id": "alert-canonical-0001"}]
        assert _fetch(
            connection, "SELECT id FROM alerts WHERE alert_id = 'ALT-002'"
        ) == [{"id": "alert-distinct-0001"}]

        transactions = _fetch(
            connection,
            "SELECT id FROM transactions WHERE transaction_id = 'TXN-001'",
        )
        assert transactions == [{"id": "txn-a-000000000001"}]

        assert _fetch(connection, "SELECT alert_id FROM evidence WHERE id = 'ev-1'") == [
            {"alert_id": "alert-canonical-0001"}
        ]
        assert _fetch(
            connection, "SELECT transaction_id FROM findings WHERE id = 'f-1'"
        ) == [{"transaction_id": "txn-a-000000000001"}]
        finding = _fetch(
            connection,
            "SELECT evidence_refs, supporting_fields FROM findings WHERE id = 'f-1'",
        )[0]
        assert json.loads(finding["evidence_refs"]) == ["txn-a-000000000001"]
        assert json.loads(finding["supporting_fields"]) == {
            "source": "alert-canonical-0001"
        }

        node = _fetch(connection, """
            SELECT alert_id, transaction_id, input_payload, output_payload
            FROM node_executions WHERE id = 'n-1'
        """)[0]
        assert node["alert_id"] == "alert-canonical-0001"
        assert node["transaction_id"] == "txn-a-000000000001"
        assert json.loads(node["input_payload"]) == {"alert_id": "alert-canonical-0001"}
        assert json.loads(node["output_payload"]) == {"txn": "txn-a-000000000001"}

        assert _fetch(connection, "SELECT alert_id FROM decisions WHERE id = 'd-1'") == [
            {"alert_id": "alert-canonical-0001"}
        ]
        narrative = _fetch(connection, """
            SELECT transaction_id, facts, indicators FROM narratives WHERE id = 'nar-1'
        """)[0]
        assert narrative["transaction_id"] == "txn-a-000000000001"
        assert json.loads(narrative["facts"]) == ["txn-a-000000000001"]
        assert json.loads(narrative["indicators"]) == [
            {"alert_ref": "alert-canonical-0001"}
        ]

        # The case_state row that already pointed at the canonical alert wins;
        # the conflicting duplicate is merged away deterministically.
        states = _fetch(connection, "SELECT id, alert_id, snapshot FROM case_state")
        assert len(states) == 1
        assert states[0]["id"] == "cs-1"
        assert states[0]["alert_id"] == "alert-canonical-0001"
        assert json.loads(states[0]["snapshot"]) == {
            "ids": ["alert-canonical-0001", "txn-a-000000000001"]
        }

        flag = _fetch(
            connection,
            "SELECT related_alert_id, business_alert_id, note FROM legacy_flags",
        )[0]
        assert flag["related_alert_id"] == "alert-canonical-0001"
        assert flag["business_alert_id"] == "ALT-001"
        assert "alert-duplicate-0001" not in flag["note"]

        case = _fetch(
            connection, "SELECT state_snapshot FROM fraud_cases WHERE id = 'case-1'"
        )[0]
        snapshot = json.loads(case["state_snapshot"])
        assert snapshot["alert"]["id"] == "alert-canonical-0001"
        assert snapshot["transactions"] == ["txn-a-000000000001"]
        assert "alert-canonical-0001" in snapshot["note"]

        alert_raw = _fetch(
            connection, "SELECT raw_data FROM alerts WHERE id = 'alert-canonical-0001'"
        )[0]
        assert json.loads(alert_raw["raw_data"]) == {
            "alert_ref": "alert-canonical-0001"
        }
        txn_raw = _fetch(
            connection, "SELECT raw_data FROM transactions WHERE id = 'txn-a-000000000001'"
        )[0]
        assert json.loads(txn_raw["raw_data"]) == {"source_txn": "txn-a-000000000001"}

        for table, name in (
            ("alerts", "uq_alerts_case_alert"),
            ("transactions", "uq_transactions_case_transaction"),
        ):
            indexes = {
                index["name"]: index
                for index in inspect(connection).get_indexes(table)
            }
            assert name in indexes
            assert bool(indexes[name]["unique"]) is True


def test_legacy_duplicates_are_deduped_and_indexed(legacy_engine, capsys):
    ensure_case_scoped_indexes(bind=legacy_engine)

    output = capsys.readouterr().out
    assert "Deduped alerts: 2 rows -> 1; created uq_alerts_case_alert" in output
    assert (
        "Deduped transactions: 2 rows -> 1; created "
        "uq_transactions_case_transaction" in output
    )
    assert "Skipped" not in output
    _assert_migrated(legacy_engine)


def test_migration_is_idempotent(legacy_engine, capsys):
    ensure_case_scoped_indexes(bind=legacy_engine)
    capsys.readouterr()

    ensure_case_scoped_indexes(bind=legacy_engine)
    output = capsys.readouterr().out
    assert "No duplicate alerts rows; uq_alerts_case_alert already present" in output
    assert (
        "No duplicate transactions rows; "
        "uq_transactions_case_transaction already present" in output
    )
    assert "Skipped" not in output
    _assert_migrated(legacy_engine)


def test_retrieved_evidence_source_migration_is_idempotent(legacy_engine):
    with legacy_engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE retrieved_evidences (
                id TEXT PRIMARY KEY,
                source_document TEXT NOT NULL
            )
        """))

    ensure_retrieved_evidence_source_columns(legacy_engine)
    ensure_retrieved_evidence_source_columns(legacy_engine)

    columns = {
        column["name"]: column
        for column in inspect(legacy_engine).get_columns("retrieved_evidences")
    }
    assert columns["source_type"]["nullable"] is False
    assert columns["source_url"]["nullable"] is True


def test_duplicate_rows_remain_rejected_after_migration(legacy_engine):
    ensure_case_scoped_indexes(bind=legacy_engine)

    with pytest.raises(Exception):
        with legacy_engine.begin() as connection:
            connection.execute(text("""
                INSERT INTO alerts
                    (id, case_id, alert_id, alert_type, trigger_reason, severity,
                     created_at)
                VALUES
                    ('alert-new', 'case-1', 'ALT-001', 'Structuring', 'Duplicate',
                     'HIGH', '2026-03-01 10:00:00')
            """))
    _assert_migrated(legacy_engine)
