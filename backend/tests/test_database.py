"""
Database unit tests - verify table creation, relationships, and seeding.
"""

import pytest
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.connection import Base
from app.database.init_db import ensure_case_scoped_indexes
from app.models.models import (
    User, FraudCase, Alert, Customer, Transaction,
    PolicySource, RetrievedEvidence, AgentFinding,
    NodeExecution, EvidenceSummary, AnalystDecision, CaseNarrative,
)


@pytest.fixture(scope="module")
def db_session():
    """Create an in-memory database isolated from the integration test DB."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


class TestTableCreation:
    """Verify that all 13 tables are created."""

    def test_all_tables_exist(self, db_session):
        result = db_session.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        )
        tables = {row[0] for row in result.fetchall()}
        expected = {
            "users", "fraud_cases", "alerts", "customers", "transactions",
            "policy_sources", "retrieved_evidences", "agent_findings",
            "node_executions", "evidence_summaries", "analyst_decisions",
            "case_narratives", "upload_history",
        }
        assert expected.issubset(tables), f"Missing tables: {expected - tables}"


class TestUserModel:
    def test_create_user(self, db_session):
        user = User(
            username="test_analyst",
            full_name="Test Analyst",
            role="Analyst",
            email="test@example.com",
        )
        db_session.add(user)
        db_session.commit()
        assert user.id is not None
        assert user.is_active == 1


class TestFraudCaseRelationships:
    def test_case_with_alert_and_customer(self, db_session):
        case = FraudCase(
            case_number="CASE-TEST-001",
            title="Test Structuring Case",
            description="Unit test case",
            status="INITIATED",
        )
        db_session.add(case)
        db_session.flush()

        alert = Alert(
            case_id=case.id,
            alert_id="ALT-TEST-001",
            alert_type="Structuring",
            trigger_reason="Multiple cash deposits below threshold",
            severity="HIGH",
            alert_timestamp=datetime(2026, 11, 1, 10, 0, 0),
        )
        db_session.add(alert)

        customer = Customer(
            case_id=case.id,
            customer_id="CUST-TEST-001",
            name="Test Customer",
            risk_rating="HIGH",
            country="US",
            customer_type="Individual",
        )
        db_session.add(customer)
        db_session.flush()

        txn = Transaction(
            case_id=case.id,
            customer_id=customer.id,
            transaction_id="TXN-TEST-001",
            transaction_date=datetime(2026, 11, 1, 10, 30, 0),
            amount=9500.00,
            currency="USD",
            transaction_type="Cash Deposit",
            channel="Branch",
        )
        db_session.add(txn)
        db_session.commit()

        # Verify relationships
        assert len(case.alerts) == 1
        assert case.alerts[0].alert_id == "ALT-TEST-001"
        assert len(case.customers) == 1
        assert len(case.transactions) == 1
        assert case.transactions[0].amount == 9500.00

    def test_case_with_evidence_and_findings(self, db_session):
        case = db_session.query(FraudCase).filter_by(case_number="CASE-TEST-001").first()

        evidence = RetrievedEvidence(
            case_id=case.id,
            chunk_id="chunk_001",
            content="Structuring involves breaking large amounts into smaller deposits.",
            source_document="AML_Red_Flags.pdf",
            page_number=5,
            similarity_score=0.92,
            query_text="structuring cash deposits",
            retrieval_node="policy_retrieval",
        )
        db_session.add(evidence)
        db_session.flush()

        finding = AgentFinding(
            case_id=case.id,
            agent_name="transaction_analysis",
            finding_type="INDICATOR",
            finding_text="Multiple cash deposits below $10,000 threshold detected.",
            evidence_references=[evidence.id],
            confidence_level="HIGH",
            verification_status="VERIFIED",
        )
        db_session.add(finding)
        db_session.commit()

        assert len(case.retrieved_evidences) == 1
        assert case.retrieved_evidences[0].similarity_score == 0.92
        assert len(case.agent_findings) == 1
        assert case.agent_findings[0].verification_status == "VERIFIED"

    def test_analyst_decision(self, db_session):
        case = db_session.query(FraudCase).filter_by(case_number="CASE-TEST-001").first()
        analyst = db_session.query(User).filter_by(username="test_analyst").first()

        decision = AnalystDecision(
            case_id=case.id,
            analyst_id=analyst.id,
            decision="APPROVE",
            rationale="Evidence clearly supports structuring activity. Multiple sub-threshold deposits.",
        )
        db_session.add(decision)
        db_session.commit()

        assert len(case.analyst_decisions) == 1
        assert case.analyst_decisions[0].decision == "APPROVE"
        assert case.analyst_decisions[0].analyst.full_name == "Test Analyst"

    def test_case_narrative(self, db_session):
        case = db_session.query(FraudCase).filter_by(case_number="CASE-TEST-001").first()

        narrative = CaseNarrative(
            case_id=case.id,
            narrative_text="Investigation found structuring activity with verified evidence.",
            facts=["Multiple cash deposits below $10,000"],
            indicators=["Deposits made across different branches"],
            hypotheses=[],
            analyst_decision_summary="Analyst approved. Structuring confirmed.",
            citations=[{"source": "AML_Red_Flags.pdf", "page": 5, "score": 0.92}],
        )
        db_session.add(narrative)
        db_session.commit()

        assert case.case_narrative is not None
        assert len(case.case_narrative.facts) == 1
        assert case.case_narrative.analyst_decision_summary is not None


class TestNodeExecution:
    def test_audit_trail(self, db_session):
        case = db_session.query(FraudCase).filter_by(case_number="CASE-TEST-001").first()

        node = NodeExecution(
            case_id=case.id,
            node_name="alert_intake",
            status="COMPLETED",
            validation_result="PASS",
            routing_decision="entity_resolution",
            model_used="qwen2.5:7b",
        )
        db_session.add(node)
        db_session.commit()

        assert len(case.node_executions) == 1
        assert case.node_executions[0].routing_decision == "entity_resolution"


class TestPolicySource:
    def test_create_policy_source(self, db_session):
        source = PolicySource(
            document_name="AML_Red_Flags_and_Suspicious_Activity_Indicators.pdf",
            file_path="/knowledge_pack/AML_Red_Flags_and_Suspicious_Activity_Indicators.pdf",
            document_type="PDF",
            total_pages=20,
            total_chunks=45,
        )
        db_session.add(source)
        db_session.commit()
        assert source.status == "ACTIVE"


def _new_case(db_session, case_number):
    case = FraudCase(
        case_number=case_number,
        title="Case for key validation",
        description="Case for key validation",
        status="INITIATED",
    )
    db_session.add(case)
    db_session.flush()
    return case


def _new_customer(db_session, case, customer_id):
    customer = Customer(
        case_id=case.id,
        customer_id=customer_id,
        name="Key validation customer",
        risk_rating="LOW",
    )
    db_session.add(customer)
    db_session.flush()
    return customer


class TestCaseScopedNaturalKeys:
    """Natural IDs are unique per case, not globally."""

    def test_same_ids_allowed_in_different_cases(self, db_session):
        cases = [_new_case(db_session, "CASE-KEY-001"), _new_case(db_session, "CASE-KEY-002")]
        for case in cases:
            customer = _new_customer(db_session, case, "CUST-KEY-SHARED")
            db_session.add(
                Alert(
                    case_id=case.id,
                    alert_id="ALT-KEY-SHARED",
                    alert_type="Structuring",
                    trigger_reason="Shared identifier in separate cases.",
                    severity="HIGH",
                    alert_timestamp=datetime(2026, 11, 1, 10, 0, 0),
                )
            )
            db_session.add(
                Transaction(
                    case_id=case.id,
                    customer_id=customer.id,
                    transaction_id="TXN-KEY-SHARED",
                    transaction_date=datetime(2026, 11, 1, 10, 30, 0),
                    amount=100.0,
                    currency="USD",
                    transaction_type="Wire",
                )
            )
        db_session.commit()

        assert db_session.query(Alert).filter_by(alert_id="ALT-KEY-SHARED").count() == 2
        assert (
            db_session.query(Transaction).filter_by(transaction_id="TXN-KEY-SHARED").count() == 2
        )

    def test_duplicate_ids_rejected_in_same_case(self, db_session):
        case = db_session.query(FraudCase).filter_by(case_number="CASE-KEY-001").one()
        customer = (
            db_session.query(Customer)
            .filter(Customer.case_id == case.id, Customer.customer_id == "CUST-KEY-SHARED")
            .one()
        )

        with pytest.raises(IntegrityError):
            db_session.add(
                Alert(
                    case_id=case.id,
                    alert_id="ALT-KEY-SHARED",
                    alert_type="Structuring",
                    trigger_reason="Duplicate identifier in the same case.",
                    severity="HIGH",
                    alert_timestamp=datetime(2026, 11, 1, 11, 0, 0),
                )
            )
            db_session.commit()
        db_session.rollback()

        with pytest.raises(IntegrityError):
            db_session.add(
                Transaction(
                    case_id=case.id,
                    customer_id=customer.id,
                    transaction_id="TXN-KEY-SHARED",
                    transaction_date=datetime(2026, 11, 1, 11, 30, 0),
                    amount=200.0,
                    currency="USD",
                    transaction_type="Wire",
                )
            )
            db_session.commit()
        db_session.rollback()


class TestCaseScopedMigration:
    def test_index_migration_is_idempotent(self):
        migration_engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=migration_engine)
        ensure_case_scoped_indexes(migration_engine)
        ensure_case_scoped_indexes(migration_engine)

        with migration_engine.connect() as connection:
            names = {
                row[0]
                for row in connection.execute(
                    text("SELECT name FROM sqlite_master WHERE type='index'")
                ).fetchall()
            }
        assert {"uq_alerts_case_alert", "uq_transactions_case_transaction"}.issubset(names)
        migration_engine.dispose()
