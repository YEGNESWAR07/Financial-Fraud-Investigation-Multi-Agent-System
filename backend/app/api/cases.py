"""Case management API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.models import FraudCase
from app.schemas.api_schemas import MessageResponse
from app.schemas.schemas import (
    AlertRead,
    AgentFindingRead,
    AnalystDecisionRead,
    CaseDetail,
    CaseNarrativeRead,
    CaseSummary,
    CustomerRead,
    EvidenceSummaryRead,
    NodeExecutionRead,
    RetrievedEvidenceRead,
    TransactionRead,
)
from app.services.case_service import get_case
from app.services.similarity_service import find_similar_cases
from app.utils.helpers import get_logger, safe_error_message

logger = get_logger(__name__)

router = APIRouter(prefix="/cases", tags=["Cases"])


def _case_or_404(db: Session, identifier: str) -> FraudCase:
    case = get_case(db, identifier)
    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case not found: {identifier}",
        )
    return case


def _to_summary(case: FraudCase) -> CaseSummary:
    return CaseSummary.model_validate(case)


@router.get("", response_model=list[CaseSummary])
def list_cases(db: Session = Depends(get_db)):
    cases = db.query(FraudCase).order_by(FraudCase.case_number).all()
    return [_to_summary(case) for case in cases]


@router.get("/{identifier}", response_model=CaseDetail)
def get_case_detail(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    return CaseDetail(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        status=case.status,
        priority=case.priority,
        workflow_status=case.workflow_status,
        current_node=case.current_node,
        created_at=case.created_at,
        updated_at=case.updated_at,
        alerts=[AlertRead.model_validate(a) for a in case.alerts],
        customers=[CustomerRead.model_validate(c) for c in case.customers],
        transactions=[TransactionRead.model_validate(t) for t in case.transactions],
        retrieved_evidences=[
            RetrievedEvidenceRead.model_validate(e) for e in case.retrieved_evidences
        ],
        agent_findings=[AgentFindingRead.model_validate(f) for f in case.agent_findings],
        node_executions=[
            NodeExecutionRead.model_validate(
                {
                    **NodeExecutionRead.model_validate(n).model_dump(),
                    "error_message": safe_error_message(n.error_message),
                }
            )
            for n in case.node_executions
        ],
        evidence_summaries=[
            EvidenceSummaryRead.model_validate(s) for s in case.evidence_summaries
        ],
        analyst_decisions=[
            AnalystDecisionRead.model_validate(item).model_dump(mode="json")
            for item in case.analyst_decisions
        ],
        case_narrative=(
            CaseNarrativeRead.model_validate(case.case_narrative).model_dump(mode="json")
            if case.case_narrative is not None
            else None
        ),
    )


@router.get("/{identifier}/state", response_model=dict)
def get_case_state(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    return case.state_snapshot or {}


@router.get("/{identifier}/similar", response_model=list[dict])
def similar_cases(
    identifier: str,
    limit: int = Query(default=3, ge=1, le=10),
    db: Session = Depends(get_db),
):
    """Find comparable cases with the local embedding model."""
    case = _case_or_404(db, identifier)
    try:
        return find_similar_cases(db, case, limit)
    except Exception:
        logger.exception("Could not compare case %s with the case inventory", identifier)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Similar cases are unavailable right now. Try again after the embedding model is ready.",
        ) from None


@router.get("/{identifier}/findings", response_model=list[dict])
def get_case_findings(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    return [
        {
            "finding_id": f.id,
            "agent_name": f.agent_name,
            "finding_type": f.finding_type,
            "statement": f.finding_text,
            "evidence_refs": f.evidence_references or [],
            "confidence": f.confidence_level,
            "verification_status": f.verification_status,
            "verification_notes": f.verification_notes,
        }
        for f in case.agent_findings
    ]


@router.get("/{identifier}/evidence", response_model=list[dict])
def get_case_evidence(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    return [
        {
            "chunk_id": e.chunk_id,
            "source_document": e.source_document,
            "source_type": e.source_type,
            "source_url": e.source_url,
            "page_number": e.page_number,
            "content": e.content,
            "similarity_score": e.similarity_score,
            "query_text": e.query_text,
        }
        for e in case.retrieved_evidences
    ]


@router.get("/{identifier}/executions", response_model=list[dict])
def get_case_executions(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    return [
        {
            "node_name": n.node_name,
            "status": n.status,
            "started_at": n.started_at.isoformat() if n.started_at else None,
            "completed_at": n.completed_at.isoformat() if n.completed_at else None,
            "validation_result": n.validation_result,
            "routing_decision": n.routing_decision,
            "error_message": safe_error_message(n.error_message),
        }
        for n in case.node_executions
    ]


@router.get("/{identifier}/narrative", response_model=dict)
def get_case_narrative(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    if case.case_narrative is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No narrative generated for {identifier}",
        )
    narrative = case.case_narrative
    return {
        "narrative_text": narrative.narrative_text,
        "facts": narrative.facts or [],
        "indicators": narrative.indicators or [],
        "hypotheses": narrative.hypotheses or [],
        "analyst_decision_summary": narrative.analyst_decision_summary,
        "citations": narrative.citations or [],
        "generated_at": narrative.generated_at.isoformat(),
    }


@router.delete("/{identifier}", response_model=MessageResponse)
def delete_case(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    db.delete(case)
    db.commit()
    return MessageResponse(message=f"Case {identifier} deleted")
