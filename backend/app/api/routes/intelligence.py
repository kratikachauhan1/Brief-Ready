from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.communication import (
    AuditLogResponse,
    ChangeAlertDecisionRequest,
    ChangeAlertResponse,
    ChangeDetectionRunResponse,
    ProjectIntelligenceOverview,
    UnifiedTimelineEntry,
)
from app.schemas.transcript import SimilarTaskMatch
from app.services import intelligence_service, timeline_service

router = APIRouter(prefix="/projects/{project_id}", tags=["communication-intelligence"])


@router.get("/intelligence/overview", response_model=ProjectIntelligenceOverview)
def get_intelligence_overview(
    project_id: int,
    db: Session = Depends(get_db),
) -> ProjectIntelligenceOverview:
    try:
        return timeline_service.get_project_intelligence_overview(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/timeline", response_model=List[UnifiedTimelineEntry])
def get_project_timeline(
    project_id: int,
    kind: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    order: str = Query(default="desc"),
    db: Session = Depends(get_db),
) -> List[UnifiedTimelineEntry]:
    try:
        return timeline_service.get_unified_project_timeline(
            db, project_id, kind=kind, search=search, order=order
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/change-alerts", response_model=List[ChangeAlertResponse])
def list_change_alerts(
    project_id: int,
    alert_kind: Optional[str] = Query(default=None, alias="kind"),
    alert_status: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> List[ChangeAlertResponse]:
    try:
        return intelligence_service.list_change_alerts(
            db, project_id, alert_kind=alert_kind, status=alert_status
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/change-alerts/detect", response_model=ChangeDetectionRunResponse)
def run_change_detection(
    project_id: int,
    focus_source_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> ChangeDetectionRunResponse:
    try:
        return intelligence_service.detect_changes_for_project(
            db, project_id, focus_source_id=focus_source_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/change-alerts/{alert_id}/decide", response_model=ChangeAlertResponse)
def decide_change_alert(
    project_id: int,
    alert_id: int,
    payload: ChangeAlertDecisionRequest,
    db: Session = Depends(get_db),
) -> ChangeAlertResponse:
    try:
        return intelligence_service.decide_change_alert(db, project_id, alert_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/audit-logs", response_model=List[AuditLogResponse])
def list_audit_logs(
    project_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[AuditLogResponse]:
    return intelligence_service.list_audit_logs(db, project_id, limit=limit)  # type: ignore[return-value]


@router.get("/tasks/similar", response_model=List[SimilarTaskMatch])
def check_similar_tasks(
    project_id: int,
    title: str = Query(..., min_length=1),
    description: str = Query(default=""),
    db: Session = Depends(get_db),
) -> List[SimilarTaskMatch]:
    return intelligence_service.find_similar_tasks(db, project_id, title=title, description=description)
