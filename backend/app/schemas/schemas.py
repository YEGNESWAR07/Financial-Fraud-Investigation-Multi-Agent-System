"""
Pydantic schemas for request/response validation and serialization.

Design decisions:
- Separate Create (input) and Read (output) schemas per entity.
- Enum strings for status fields to enforce valid values.
- ConfigDict with from_attributes=True for seamless ORM -> Pydantic conversion.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class UserRole(str, Enum):
    ANALYST = "Analyst"
    ADMINISTRATOR = "Administrator"
    REVIEWER = "Reviewer"


class CaseStatus(str, Enum):
    INITIATED = "INITIATED"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_REVIEW = "PENDING_REVIEW"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


class WorkflowStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    AWAITING_REVIEW = "AWAITING_REVIEW"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"
    MANUAL_REVIEW = "MANUAL_REVIEW"


class Priority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class FindingType(str, Enum):
    FACT = "FACT"
    INDICATOR = "INDICATOR"
    HYPOTHESIS = "HYPOTHESIS"


class VerificationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    NOT_EVIDENCED = "NOT_EVIDENCED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class AnalystDecisionType(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    REQUEST_MORE_EVIDENCE = "REQUEST_MORE_EVIDENCE"


class NodeStatus(str, Enum):
    STARTED = "STARTED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    full_name: str
    role: str
    email: Optional[str] = None
    created_at: datetime
    is_active: int


# ---------------------------------------------------------------------------
# Alert
# ---------------------------------------------------------------------------

class AlertCreate(BaseModel):
    alert_id: str
    alert_type: str
    trigger_reason: str
    severity: Severity = Severity.MEDIUM
    source_system: Optional[str] = None
    alert_timestamp: datetime
    raw_data: Optional[dict] = None


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    alert_id: str
    alert_type: str
    trigger_reason: str
    severity: str
    source_system: Optional[str] = None
    alert_timestamp: datetime
    raw_data: Optional[dict] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------

class CustomerCreate(BaseModel):
    customer_id: str
    name: str
    risk_rating: str = "MEDIUM"
    account_open_date: Optional[datetime] = None
    country: Optional[str] = None
    customer_type: Optional[str] = None
    pep_status: int = 0
    sanctions_flag: int = 0
    profile_data: Optional[dict] = None


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    customer_id: str
    name: str
    risk_rating: str
    account_open_date: Optional[datetime] = None
    country: Optional[str] = None
    customer_type: Optional[str] = None
    pep_status: int
    sanctions_flag: int
    profile_data: Optional[dict] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Transaction
# ---------------------------------------------------------------------------

class TransactionCreate(BaseModel):
    transaction_id: str
    customer_id: str  # references Customer.customer_id
    transaction_date: datetime
    amount: float
    currency: str = "USD"
    transaction_type: str
    channel: Optional[str] = None
    counterparty: Optional[str] = None
    counterparty_country: Optional[str] = None
    description: Optional[str] = None
    is_suspicious: int = 0
    raw_data: Optional[dict] = None


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    customer_id: str
    transaction_id: str
    transaction_date: datetime
    amount: float
    currency: str
    transaction_type: str
    channel: Optional[str] = None
    counterparty: Optional[str] = None
    counterparty_country: Optional[str] = None
    description: Optional[str] = None
    is_suspicious: int
    raw_data: Optional[dict] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# RetrievedEvidence
# ---------------------------------------------------------------------------

class RetrievedEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    chunk_id: str
    content: str
    source_document: str
    source_type: str = "LOCAL"
    source_url: Optional[str] = None
    page_number: int
    similarity_score: float
    query_text: Optional[str] = None
    retrieval_node: Optional[str] = None
    retrieved_at: datetime


# ---------------------------------------------------------------------------
# AgentFinding
# ---------------------------------------------------------------------------

class AgentFindingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    agent_name: str
    finding_type: str
    finding_text: str
    evidence_references: Optional[list] = None
    confidence_level: Optional[str] = None
    verification_status: str
    verification_notes: Optional[str] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# NodeExecution
# ---------------------------------------------------------------------------

class NodeExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    node_name: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    validation_result: Optional[str] = None
    routing_decision: Optional[str] = None
    model_used: Optional[str] = None
    embedding_model_used: Optional[str] = None
    error_message: Optional[str] = None
    execution_metadata: Optional[dict] = None


# ---------------------------------------------------------------------------
# EvidenceSummary
# ---------------------------------------------------------------------------

class EvidenceSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    summary_text: str
    verified_findings: Optional[list] = None
    policy_citations: Optional[list] = None
    validation_outcomes: Optional[list] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# AnalystDecision
# ---------------------------------------------------------------------------

class AnalystDecisionCreate(BaseModel):
    analyst_id: Optional[str] = None
    decision: AnalystDecisionType
    rationale: str = Field(..., min_length=10, description="Mandatory rationale for the decision")
    additional_notes: Optional[str] = None


class AnalystDecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    analyst_id: Optional[str] = None
    decision: str
    rationale: str
    additional_notes: Optional[str] = None
    decided_at: datetime


# ---------------------------------------------------------------------------
# CaseNarrative
# ---------------------------------------------------------------------------

class CaseNarrativeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_id: str
    narrative_text: str
    facts: Optional[list] = None
    indicators: Optional[list] = None
    hypotheses: Optional[list] = None
    analyst_decision_summary: Optional[str] = None
    citations: Optional[list] = None
    generated_at: datetime


# ---------------------------------------------------------------------------
# FraudCase (composite)
# ---------------------------------------------------------------------------

class CaseCreate(BaseModel):
    """Payload to create a new fraud investigation case."""
    case_number: str
    title: str
    description: Optional[str] = None
    priority: Priority = Priority.MEDIUM
    alerts: list[AlertCreate]
    customers: list[CustomerCreate]
    transactions: list[TransactionCreate]


class CaseSummary(BaseModel):
    """Lightweight case listing."""
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_number: str
    title: str
    status: str
    priority: str
    workflow_status: str
    current_node: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CaseDetail(BaseModel):
    """Full case detail with all related entities."""
    model_config = ConfigDict(from_attributes=True)
    id: str
    case_number: str
    title: str
    description: Optional[str] = None
    status: str
    priority: str
    workflow_status: str
    current_node: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    alerts: list[AlertRead] = []
    customers: list[CustomerRead] = []
    transactions: list[TransactionRead] = []
    retrieved_evidences: list[RetrievedEvidenceRead] = []
    agent_findings: list[AgentFindingRead] = []
    node_executions: list[NodeExecutionRead] = []
    evidence_summaries: list[EvidenceSummaryRead] = []
    analyst_decisions: list[AnalystDecisionRead] = []
    case_narrative: Optional[CaseNarrativeRead] = None


# ---------------------------------------------------------------------------
# Dashboard stats
# ---------------------------------------------------------------------------

class DashboardStats(BaseModel):
    total_cases: int
    pending_cases: int
    completed_cases: int
    error_cases: int
    alert_count: int
