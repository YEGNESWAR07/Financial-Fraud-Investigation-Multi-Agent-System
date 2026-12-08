"""Dashboard summary API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.models import Alert, FraudCase
from app.schemas.api_schemas import SeverityCount, SeverityMixResponse
from app.schemas.schemas import DashboardStats

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStats)
def dashboard_stats(db: Session = Depends(get_db)):
    return DashboardStats(
        total_cases=db.query(FraudCase).count(),
        pending_cases=db.query(FraudCase)
        .filter(FraudCase.workflow_status.in_(["PENDING", "RUNNING", "AWAITING_REVIEW"]))
        .count(),
        completed_cases=db.query(FraudCase)
        .filter(FraudCase.workflow_status == "COMPLETED")
        .count(),
        error_cases=db.query(FraudCase)
        .filter(
            FraudCase.workflow_status.in_(["ERROR", "MANUAL_REVIEW"])
        )
        .count(),
        alert_count=db.query(Alert).count(),
    )


@router.get("/severity-mix", response_model=SeverityMixResponse)
def dashboard_severity_mix(db: Session = Depends(get_db)):
    """Aggregate alert severities in one query for dashboard charts."""
    rows = (
        db.query(Alert.severity, func.count(Alert.id))
        .group_by(Alert.severity)
        .order_by(func.count(Alert.id).desc(), Alert.severity)
        .all()
    )
    severities = [
        SeverityCount(severity=severity or "UNKNOWN", count=count)
        for severity, count in rows
    ]
    return SeverityMixResponse(
        total_alerts=sum(item.count for item in severities),
        severities=severities,
    )
