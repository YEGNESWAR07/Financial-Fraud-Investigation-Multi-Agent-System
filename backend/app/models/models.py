"""
SQLAlchemy ORM models for the Financial Fraud Investigation System.



Design decisions:
- UUIDs stored as strings for SQLite portability.
- Timestamps default to UTC via func.now().
- JSON columns used for flexible nested data (supported natively by SQLite >= 3.9).
- All relationships use back_populates for explicit bi-directional navigation.
- Indexes on foreign keys and frequently filtered columns (status, role, case_id).
"""

import uuid

from sqlalchemy import (
    Column, String, Integer, Float, Text, DateTime, ForeignKey, JSON, Index,
    UniqueConstraint, func,
)
from sqlalchemy.orm import relationship

from app.database.connection import Base


def _uuid() -> str:
    """Generate a new UUID4 string."""
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=_uuid)
    username = Column(String(100), unique=True, nullable=False)
    full_name = Column(String(200), nullable=False)
    role = Column(String(50), nullable=False)  # Analyst, Administrator, Reviewer
    email = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    is_active = Column(Integer, default=1, nullable=False)

    # Relationships
    analyst_decisions = relationship("AnalystDecision", back_populates="analyst")

    __table_args__ = (
        Index("ix_users_role", "role"),
        Index("ix_users_username", "username"),
    )


# ---------------------------------------------------------------------------
# FraudCase
# ---------------------------------------------------------------------------
class FraudCase(Base):
    __tablename__ = "fraud_cases"

    id = Column(String, primary_key=True, default=_uuid)
    case_number = Column(String(50), unique=True, nullable=False)
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default="INITIATED", nullable=False)
    priority = Column(String(20), default="MEDIUM", nullable=False)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    workflow_status = Column(String(50), default="PENDING", nullable=False)
    current_node = Column(String(100), nullable=True)
    state_snapshot = Column(JSON, nullable=True)

    # Relationships
    alerts = relationship("Alert", back_populates="fraud_case", cascade="all, delete-orphan")
    customers = relationship("Customer", back_populates="fraud_case", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="fraud_case", cascade="all, delete-orphan")
    retrieved_evidences = relationship("RetrievedEvidence", back_populates="fraud_case", cascade="all, delete-orphan")
    agent_findings = relationship("AgentFinding", back_populates="fraud_case", cascade="all, delete-orphan")
    node_executions = relationship("NodeExecution", back_populates="fraud_case", cascade="all, delete-orphan")
    evidence_summaries = relationship("EvidenceSummary", back_populates="fraud_case", cascade="all, delete-orphan")
    analyst_decisions = relationship("AnalystDecision", back_populates="fraud_case", cascade="all, delete-orphan")
    case_narrative = relationship("CaseNarrative", back_populates="fraud_case", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_fraud_cases_status", "status"),
        Index("ix_fraud_cases_workflow_status", "workflow_status"),
        Index("ix_fraud_cases_case_number", "case_number"),
    )


# ---------------------------------------------------------------------------
# Alert
# ---------------------------------------------------------------------------
class Alert(Base):
    __tablename__ = "alerts"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    alert_id = Column(String(50), nullable=False)
    alert_type = Column(String(100), nullable=False)
    trigger_reason = Column(Text, nullable=False)
    severity = Column(String(20), default="MEDIUM", nullable=False)
    source_system = Column(String(100), nullable=True)
    alert_timestamp = Column(DateTime, nullable=False)
    raw_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="alerts")

    __table_args__ = (
        UniqueConstraint("case_id", "alert_id", name="uq_alerts_case_alert"),
        Index("ix_alerts_case_id_alert_id", "case_id", "alert_id"),
        Index("ix_alerts_case_id", "case_id"),
        Index("ix_alerts_alert_type", "alert_type"),
    )


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------
class Customer(Base):
    __tablename__ = "customers"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    customer_id = Column(String(50), nullable=False)
    name = Column(String(200), nullable=False)
    risk_rating = Column(String(20), default="MEDIUM", nullable=False)
    account_open_date = Column(DateTime, nullable=True)
    country = Column(String(100), nullable=True)
    customer_type = Column(String(50), nullable=True)  # Individual, Corporate
    pep_status = Column(Integer, default=0, nullable=False)  # 0=No, 1=Yes
    sanctions_flag = Column(Integer, default=0, nullable=False)
    profile_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="customers")
    transactions = relationship("Transaction", back_populates="customer", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_customers_case_id", "case_id"),
        Index("ix_customers_customer_id", "customer_id"),
    )


# ---------------------------------------------------------------------------
# Transaction
# ---------------------------------------------------------------------------
class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    customer_id = Column(String, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    transaction_id = Column(String(50), nullable=False)
    transaction_date = Column(DateTime, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="USD", nullable=False)
    transaction_type = Column(String(50), nullable=False)  # Wire, Cash, ACH, Card
    channel = Column(String(50), nullable=True)  # Online, Branch, ATM
    counterparty = Column(String(200), nullable=True)
    counterparty_country = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    is_suspicious = Column(Integer, default=0, nullable=False)
    raw_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="transactions")
    customer = relationship("Customer", back_populates="transactions")

    __table_args__ = (
        UniqueConstraint("case_id", "transaction_id", name="uq_transactions_case_transaction"),
        Index("ix_transactions_case_id_transaction_id", "case_id", "transaction_id"),
        Index("ix_transactions_case_id", "case_id"),
        Index("ix_transactions_customer_id", "customer_id"),
        Index("ix_transactions_transaction_date", "transaction_date"),
    )


# ---------------------------------------------------------------------------
# PolicySource (approved knowledge documents)
# ---------------------------------------------------------------------------
class PolicySource(Base):
    __tablename__ = "policy_sources"

    id = Column(String, primary_key=True, default=_uuid)
    document_name = Column(String(300), nullable=False)
    file_path = Column(String(500), nullable=False)
    document_type = Column(String(50), default="PDF", nullable=False)
    total_pages = Column(Integer, nullable=True)
    total_chunks = Column(Integer, nullable=True)
    ingested_at = Column(DateTime, default=func.now(), nullable=False)
    status = Column(String(50), default="ACTIVE", nullable=False)

    # Relationships
    retrieved_evidences = relationship("RetrievedEvidence", back_populates="policy_source")

    __table_args__ = (
        Index("ix_policy_sources_status", "status"),
    )


# ---------------------------------------------------------------------------
# RetrievedEvidence
# ---------------------------------------------------------------------------
class RetrievedEvidence(Base):
    __tablename__ = "retrieved_evidences"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    policy_source_id = Column(String, ForeignKey("policy_sources.id", ondelete="SET NULL"), nullable=True)
    chunk_id = Column(String(100), nullable=False)
    content = Column(Text, nullable=False)
    source_document = Column(String(300), nullable=False)
    source_type = Column(String(30), default="LOCAL", nullable=False)
    source_url = Column(String(2048), nullable=True)
    page_number = Column(Integer, nullable=False)
    similarity_score = Column(Float, nullable=False)
    query_text = Column(Text, nullable=True)
    retrieval_node = Column(String(100), nullable=True)  # Which agent triggered retrieval
    retrieved_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="retrieved_evidences")
    policy_source = relationship("PolicySource", back_populates="retrieved_evidences")

    __table_args__ = (
        Index("ix_retrieved_evidences_case_id", "case_id"),
        Index("ix_retrieved_evidences_chunk_id", "chunk_id"),
    )


# ---------------------------------------------------------------------------
# AgentFinding
# ---------------------------------------------------------------------------
class AgentFinding(Base):
    __tablename__ = "agent_findings"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    agent_name = Column(String(100), nullable=False)
    finding_type = Column(String(50), nullable=False)  # FACT, INDICATOR, HYPOTHESIS
    finding_text = Column(Text, nullable=False)
    evidence_references = Column(JSON, nullable=True)  # List of RetrievedEvidence IDs
    confidence_level = Column(String(20), nullable=True)  # HIGH, MEDIUM, LOW
    verification_status = Column(String(50), default="PENDING", nullable=False)  # VERIFIED, NOT_EVIDENCED, INSUFFICIENT_EVIDENCE
    verification_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="agent_findings")

    __table_args__ = (
        Index("ix_agent_findings_case_id", "case_id"),
        Index("ix_agent_findings_agent_name", "agent_name"),
        Index("ix_agent_findings_verification_status", "verification_status"),
    )


# ---------------------------------------------------------------------------
# NodeExecution (audit trail)
# ---------------------------------------------------------------------------
class NodeExecution(Base):
    __tablename__ = "node_executions"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    node_name = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)  # STARTED, COMPLETED, FAILED, SKIPPED
    started_at = Column(DateTime, default=func.now(), nullable=False)
    completed_at = Column(DateTime, nullable=True)
    validation_result = Column(String(50), nullable=True)
    routing_decision = Column(String(100), nullable=True)  # next_node, error_path, manual_review
    model_used = Column(String(100), nullable=True)
    embedding_model_used = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    execution_metadata = Column(JSON, nullable=True)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="node_executions")

    __table_args__ = (
        Index("ix_node_executions_case_id", "case_id"),
        Index("ix_node_executions_node_name", "node_name"),
        Index("ix_node_executions_status", "status"),
    )


# ---------------------------------------------------------------------------
# EvidenceSummary
# ---------------------------------------------------------------------------
class EvidenceSummary(Base):
    __tablename__ = "evidence_summaries"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    summary_text = Column(Text, nullable=False)
    verified_findings = Column(JSON, nullable=True)  # List of verified AgentFinding IDs
    policy_citations = Column(JSON, nullable=True)  # List of RetrievedEvidence citations
    validation_outcomes = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="evidence_summaries")

    __table_args__ = (
        Index("ix_evidence_summaries_case_id", "case_id"),
    )


# ---------------------------------------------------------------------------
# AnalystDecision
# ---------------------------------------------------------------------------
class AnalystDecision(Base):
    __tablename__ = "analyst_decisions"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False)
    analyst_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decision = Column(String(50), nullable=False)  # APPROVE, REJECT, REQUEST_MORE_EVIDENCE
    rationale = Column(Text, nullable=False)
    additional_notes = Column(Text, nullable=True)
    decided_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="analyst_decisions")
    analyst = relationship("User", back_populates="analyst_decisions")

    __table_args__ = (
        Index("ix_analyst_decisions_case_id", "case_id"),
        Index("ix_analyst_decisions_decision", "decision"),
    )


# ---------------------------------------------------------------------------
# CaseNarrative (final report)
# ---------------------------------------------------------------------------
class CaseNarrative(Base):
    __tablename__ = "case_narratives"

    id = Column(String, primary_key=True, default=_uuid)
    case_id = Column(String, ForeignKey("fraud_cases.id", ondelete="CASCADE"), nullable=False, unique=True)
    narrative_text = Column(Text, nullable=False)
    facts = Column(JSON, nullable=True)  # Distinct list of verified facts
    indicators = Column(JSON, nullable=True)  # Behavioral indicators
    hypotheses = Column(JSON, nullable=True)  # Unverified hypotheses
    analyst_decision_summary = Column(Text, nullable=True)
    citations = Column(JSON, nullable=True)  # Full citation list
    generated_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    fraud_case = relationship("FraudCase", back_populates="case_narrative")

    __table_args__ = (
        Index("ix_case_narratives_case_id", "case_id"),
    )


# ---------------------------------------------------------------------------
# UploadHistory (file upload audit)
# ---------------------------------------------------------------------------
class UploadHistory(Base):
    __tablename__ = "upload_history"

    id = Column(String, primary_key=True, default=_uuid)
    category = Column(String(20), nullable=False)  # CASES, KNOWLEDGE
    filename = Column(String(200), nullable=False)
    stored_path = Column(String(500), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    rows_count = Column(Integer, nullable=True)
    pages_count = Column(Integer, nullable=True)
    text_chars = Column(Integer, nullable=True)
    uploaded_at = Column(DateTime, default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_upload_history_category", "category"),
        Index("ix_upload_history_uploaded_at", "uploaded_at"),
    )
