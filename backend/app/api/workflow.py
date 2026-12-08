"""Workflow control API routes (start, status, analyst decision, reset)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.models import FraudCase
from app.schemas.api_schemas import (
    WorkflowDecisionRequest,
    WorkflowExecutionErrorDetail,
    WorkflowResetResponse,
    WorkflowStartResponse,
    WorkflowStatusResponse,
)
from app.schemas.schemas import AnalystDecisionRead
from app.services.progress_registry import is_active
from app.services.workflow_service import (
    WorkflowError,
    WorkflowExecutionError,
    reset_workflow,
    resolve_case,
    start_investigation_background,
    submit_decision,
    submit_decision_background,
    thread_id_for,
    validate_decision_ready,
    workflow_status,
)
from app.utils import config
from app.utils.helpers import SAFE_ERROR_CODES, get_logger, safe_error_message

logger = get_logger(__name__)

router = APIRouter(prefix="/workflow", tags=["Workflow"])

# These modes can invoke the CPU-bound local model after a decision. A request
# for more evidence also replays retrieval/review, so both are backgrounded.
MODEL_BACKGROUND_MODES = {"hybrid", "full"}


def _decision_uses_background(decision: str) -> bool:
    """Return whether a decision needs the non-blocking 202 path."""
    return (
        config.LLM_MODE in MODEL_BACKGROUND_MODES
        or decision == "REQUEST_MORE_EVIDENCE"
    )


def _case_or_404(db: Session, identifier: str) -> FraudCase:
    """Resolve a case, turning a workflow lookup failure into a controlled 404."""
    try:
        return resolve_case(db, identifier)
    except WorkflowError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case not found: {identifier}",
        ) from exc


def _workflow_call(function, *args, **kwargs):
    """Run a workflow operation with controlled conflict/execution errors."""
    try:
        return function(*args, **kwargs)
    except WorkflowError as exc:
        detail = safe_error_message(str(exc)) or SAFE_ERROR_CODES["WORKFLOW_CONFLICT"]
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=detail
        ) from exc
    except WorkflowExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.as_detail()
        ) from exc
    except Exception as exc:
        correlation_id = uuid.uuid4().hex[:12]
        logger.exception(
            "Workflow request failed (correlation_id=%s)", correlation_id
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "INTERNAL_ERROR",
                "message": SAFE_ERROR_CODES["INTERNAL_ERROR"],
                "correlation_id": correlation_id,
            },
        ) from exc


@router.post(
    "/cases/{identifier}/start",
    response_model=WorkflowStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={502: {"model": WorkflowExecutionErrorDetail}},
)
def start_case_workflow(
    identifier: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    case = _case_or_404(db, identifier)
    existing_status = case.workflow_status
    active_run = is_active(case.case_number)

    # A paused review, a finished report, or an invocation already in progress
    # is returned by the background worker without replaying the graph. Every
    # other state is a genuine new run, including a RUNNING state left behind by
    # a process that died mid-investigation.
    fresh = not (
        active_run or existing_status in {"AWAITING_REVIEW", "COMPLETED"}
    )

    if fresh:
        snapshot = dict(case.state_snapshot or {})
        snapshot["error_message"] = None
        case.workflow_status = "RUNNING"
        case.current_node = "alert_intake"
        case.state_snapshot = snapshot
        db.commit()

    background_tasks.add_task(
        start_investigation_background, case.case_number, fresh=fresh
    )
    return {
        "case_id": case.id,
        "case_number": case.case_number,
        "thread_id": thread_id_for(case),
        "status": "RUNNING",
        "workflow_status": "RUNNING",
        "current_node": case.current_node if not fresh else "alert_intake",
        "review_payload": None,
        "state": {},
        "resumed": False,
        "message": "Investigation started. Poll the status endpoint for progress.",
    }


@router.get("/cases/{identifier}/status", response_model=WorkflowStatusResponse)
def get_workflow_status(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    result = _workflow_call(workflow_status, db, case)
    return {**result, "error_message": safe_error_message(result.get("error_message"))}


@router.post(
    "/cases/{identifier}/decision",
    response_model=WorkflowStartResponse,
    responses={
        202: {"model": WorkflowStartResponse},
        502: {"model": WorkflowExecutionErrorDetail},
    },
)
def submit_analyst_decision(
    identifier: str,
    payload: WorkflowDecisionRequest,
    background_tasks: BackgroundTasks,
    response: Response,
    db: Session = Depends(get_db),
):
    case = _case_or_404(db, identifier)

    if _decision_uses_background(payload.decision):
        # Validate the human-review gate before accepting the request, then mark
        # the case RUNNING so UI polling observes the in-flight work. The worker
        # reuses the same submit_decision() path but skips the now-stale status
        # check while still verifying the LangGraph checkpoint.
        _workflow_call(validate_decision_ready, case)
        next_node = (
            "policy_retrieval"
            if payload.decision == "REQUEST_MORE_EVIDENCE"
            else "narrative"
        )
        snapshot = dict(case.state_snapshot or {})
        snapshot["error_message"] = None
        case.workflow_status = "RUNNING"
        case.current_node = next_node
        case.state_snapshot = snapshot
        db.commit()

        background_tasks.add_task(
            submit_decision_background,
            case.case_number,
            payload.decision,
            payload.rationale,
            payload.analyst_id,
            payload.additional_notes,
        )
        response.status_code = status.HTTP_202_ACCEPTED
        if payload.decision == "REQUEST_MORE_EVIDENCE":
            message = (
                "Decision accepted. Re-review is running; poll the status "
                "endpoint for the updated evidence."
            )
        else:
            message = (
                "Decision accepted. Narrative generation is running; poll the "
                "status endpoint for the final report."
            )
        return {
            "case_id": case.id,
            "case_number": case.case_number,
            "thread_id": thread_id_for(case),
            "status": "RUNNING",
            "workflow_status": "RUNNING",
            "current_node": next_node,
            "review_payload": None,
            "state": {},
            "resumed": True,
            "message": message,
        }

    result = _workflow_call(
        submit_decision,
        db,
        case,
        decision=payload.decision,
        rationale=payload.rationale,
        analyst_id=payload.analyst_id,
        additional_notes=payload.additional_notes,
    )

    if result["status"] == "AWAITING_REVIEW":
        message = "More evidence requested. Workflow paused at analyst review again."
    elif result["status"] == "COMPLETED":
        message = "Analyst decision recorded. Final narrative generated."
    else:
        message = f"Workflow stopped with status {result['status']}."
    return {**result, "message": message}


@router.post("/cases/{identifier}/reset", response_model=WorkflowResetResponse)
def reset_case_workflow(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    return _workflow_call(reset_workflow, db, case)


@router.get("/cases/{identifier}/decisions", response_model=list[dict])
def list_analyst_decisions(identifier: str, db: Session = Depends(get_db)):
    case = _case_or_404(db, identifier)
    return [
        AnalystDecisionRead.model_validate(d).model_dump(mode="json")
        for d in sorted(case.analyst_decisions, key=lambda d: d.decided_at)
    ]
