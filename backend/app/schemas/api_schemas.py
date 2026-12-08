"""Pydantic models for API request and response bodies."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class WorkflowStartResponse(BaseModel):
    case_id: str
    case_number: str
    thread_id: str
    status: str
    workflow_status: str
    current_node: str | None
    review_payload: dict[str, Any] | None
    state: dict[str, Any] = Field(default_factory=dict)
    resumed: bool
    message: str


class WorkflowExecutionErrorDetail(BaseModel):
    code: str
    message: str
    correlation_id: str


class ReviewPayload(BaseModel):
    node: str
    case_id: str
    case_number: str
    evidence_summary: dict[str, Any]
    findings: list[dict[str, Any]]
    verification_results: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    allowed_decisions: list[str]


class WorkflowDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVE|REJECT|REQUEST_MORE_EVIDENCE)$")
    rationale: str = Field(..., min_length=10)
    analyst_id: str | None = "analyst_01"
    additional_notes: str = ""


class WorkflowStatusResponse(BaseModel):
    case_id: str
    case_number: str
    thread_id: str
    status: str
    workflow_status: str
    current_node: str | None
    review_payload: dict[str, Any] | None
    completed_nodes: list[str]
    error_message: str | None
    has_final_report: bool


class WorkflowResetResponse(BaseModel):
    case_number: str
    thread_id: str
    status: str
    message: str


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=3)
    top_k: int = Field(default=3, ge=1, le=10)


class KnowledgeSearchResponse(BaseModel):
    query: str
    results: list[dict[str, Any]]


class KnowledgeStatusResponse(BaseModel):
    status: str
    collection_name: str
    persist_directory: str
    vector_count: int
    documents: list[dict[str, Any]] = []


class DataLoadResponse(BaseModel):
    status: str
    message: str
    cases: int
    customers: int
    transactions: int
    alerts: int


class FileUploadResult(BaseModel):
    filename: str
    dataset: str | None = None
    rows: int | None = None
    pages: int | None = None
    text_chars: int | None = None


class DataUploadResponse(DataLoadResponse):
    files: list[FileUploadResult] = Field(default_factory=list)
    inserted: int = 0
    updated: int = 0
    skipped: int = 0


class KnowledgeUploadResponse(BaseModel):
    status: str
    message: str
    files: list[FileUploadResult] = Field(default_factory=list)
    vector_count: int


class UploadHistoryItem(BaseModel):
    id: str
    category: str
    filename: str
    stored_path: str
    size_bytes: int
    rows_count: int | None = None
    pages_count: int | None = None
    text_chars: int | None = None
    uploaded_at: str | None = None
    file_exists: bool


class MessageResponse(BaseModel):
    message: str


class SeverityCount(BaseModel):
    severity: str
    count: int


class SeverityMixResponse(BaseModel):
    total_alerts: int
    severities: list[SeverityCount]
