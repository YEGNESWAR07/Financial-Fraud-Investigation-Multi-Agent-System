"""
Pydantic schemas for schema-validated agent outputs.

No model output is stored or displayed until it validates against these models.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FindingType = Literal["FACT", "INDICATOR", "HYPOTHESIS"]
VerificationStatus = Literal[
    "VERIFIED", "NOT_EVIDENCED", "INSUFFICIENT_EVIDENCE"
]


class AgentFinding(BaseModel):
    finding_type: FindingType
    statement: str = Field(..., min_length=8)
    evidence_refs: list[str] = Field(default_factory=list)
    confidence: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    notes: str = ""


class EntityLink(BaseModel):
    from_id: str = Field(..., alias="from")
    to_id: str = Field(..., alias="to")
    basis: str = Field(..., min_length=3)

    model_config = {"populate_by_name": True}


class EntityResolutionOutput(BaseModel):
    primary_customer: str
    related_customers: list[str] = Field(default_factory=list)
    accounts: list[str] = Field(default_factory=list)
    explicit_links: list[EntityLink] = Field(default_factory=list)
    resolution_notes: str = ""


class TransactionAnalysisOutput(BaseModel):
    summary: str = Field(..., min_length=10)
    facts: list[AgentFinding] = Field(default_factory=list)


class PatternAnalysisOutput(BaseModel):
    summary: str = Field(..., min_length=10)
    findings: list[AgentFinding] = Field(default_factory=list)


class VerificationOutput(BaseModel):
    results: list["VerificationResultItem"] = Field(default_factory=list)


class VerificationResultItem(BaseModel):
    statement: str = Field(..., min_length=8)
    status: VerificationStatus
    reason: str = Field(..., min_length=5)


class EvidenceSummaryOutput(BaseModel):
    summary_text: str = Field(..., min_length=20)
    verified_finding_ids: list[str] = Field(default_factory=list)
    evidence_gaps: list[str] = Field(default_factory=list)


class NarrativeOutput(BaseModel):
    narrative_text: str = Field(..., min_length=40)
    facts: list[str] = Field(default_factory=list)
    indicators: list[str] = Field(default_factory=list)
    hypotheses: list[str] = Field(default_factory=list)
    analyst_decision_summary: str = ""


VerificationOutput.model_rebuild()
