from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.client import Client
from app.models.meeting import Meeting
from app.models.project import Project
from app.models.project_management import ActivityEvent, Milestone, Task
from app.models.transcript_suggestion import TranscriptSuggestion
from app.schemas.common import DashboardStats
from app.services import project_service, workspace_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

_COMPLETED_PROJECT_STATUSES = {"completed", "cancelled"}


@router.get("/stats", response_model=DashboardStats)
def read_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStats:
    """Return real aggregate metrics computed directly from SQLite tables."""
    return project_service.get_dashboard_stats(db)


@router.get("/overview")
def read_dashboard_overview(db: Session = Depends(get_db)) -> dict:
    """Return operational overview data for the main workspace dashboard."""
    ws = workspace_service.get_current_workspace(db)
    ws_filter = workspace_service.project_workspace_filter(Project, ws.id)
    ws_project_ids = select(Project.id).where(ws_filter)
    today = date.today()
    now_dt = datetime.now(timezone.utc)
    horizon = today + timedelta(days=21)

    total_clients = (
        db.scalar(select(func.count(Client.id)).where(Client.workspace_id == ws.id)) or 0
    )
    active_projects = (
        db.scalar(
            select(func.count(Project.id)).where(
                ws_filter,
                Project.status.notin_(_COMPLETED_PROJECT_STATUSES),
            )
        )
        or 0
    )
    total_projects = db.scalar(select(func.count(Project.id)).where(ws_filter)) or 0
    pending_tasks_count = (
        db.scalar(
            select(func.count(Task.id)).where(
                Task.project_id.in_(ws_project_ids),
                Task.status != "completed",
            )
        )
        or 0
    )
    overdue_tasks_count = (
        db.scalar(
            select(func.count(Task.id)).where(
                Task.project_id.in_(ws_project_ids),
                Task.status != "completed",
                Task.due_date.is_not(None),
                Task.due_date < today,
            )
        )
        or 0
    )
    pending_suggestions_count = (
        db.scalar(
            select(func.count(TranscriptSuggestion.id)).where(
                TranscriptSuggestion.workspace_id == ws.id,
                TranscriptSuggestion.approval_status == "pending",
            )
        )
        or 0
    )

    # Upcoming deadlines (milestones + urgent/dated tasks)
    upcoming_milestones = list(
        db.scalars(
            select(Milestone)
            .options(selectinload(Milestone.project))
            .where(
                Milestone.project_id.in_(ws_project_ids),
                Milestone.status != "completed",
                Milestone.due_date.is_not(None),
                Milestone.due_date <= horizon,
            )
            .order_by(Milestone.due_date.asc())
            .limit(6)
        ).all()
    )

    attention_tasks = list(
        db.scalars(
            select(Task)
            .options(selectinload(Task.project))
            .where(
                Task.project_id.in_(ws_project_ids),
                Task.status != "completed",
            )
            .order_by(
                Task.due_date.is_(None),
                Task.due_date.asc(),
                Task.id.desc(),
            )
            .limit(7)
        ).all()
    )

    upcoming_meetings = list(
        db.scalars(
            select(Meeting)
            .options(selectinload(Meeting.project), selectinload(Meeting.client))
            .where(
                Meeting.workspace_id == ws.id,
                Meeting.status == "scheduled",
                Meeting.start_time >= now_dt - timedelta(hours=2),
            )
            .order_by(Meeting.start_time.asc())
            .limit(5)
        ).all()
    )

    recent_activity = list(
        db.scalars(
            select(ActivityEvent)
            .options(selectinload(ActivityEvent.project))
            .where(ActivityEvent.workspace_id == ws.id)
            .order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
            .limit(8)
        ).all()
    )

    return {
        "metrics": {
            "active_projects": active_projects,
            "total_projects": total_projects,
            "total_clients": total_clients,
            "pending_tasks": pending_tasks_count,
            "overdue_tasks": overdue_tasks_count,
            "upcoming_deadlines": len(upcoming_milestones),
            "pending_approvals": pending_suggestions_count,
        },
        "upcoming_deadlines": [
            {
                "id": m.id,
                "title": m.title,
                "due_date": m.due_date.isoformat() if m.due_date else None,
                "status": m.status,
                "project_id": m.project_id,
                "project_name": m.project.name if m.project else None,
                "is_overdue": bool(m.due_date and m.due_date < today),
            }
            for m in upcoming_milestones
        ],
        "tasks_requiring_attention": [
            {
                "id": t.id,
                "title": t.title,
                "status": t.status,
                "priority": t.priority,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "project_id": t.project_id,
                "project_name": t.project.name if t.project else None,
                "is_overdue": bool(t.due_date and t.due_date < today),
            }
            for t in attention_tasks
        ],
        "upcoming_meetings": [
            {
                "id": m.id,
                "title": m.title,
                "start_time": m.start_time.isoformat(),
                "project_id": m.project_id,
                "project_name": m.project.name if m.project else None,
                "client_name": m.client.name if m.client else None,
                "meet_link": m.meet_link,
                "transcription_status": m.transcription_status,
            }
            for m in upcoming_meetings
        ],
        "recent_activity": [
            {
                "id": a.id,
                "summary": a.summary,
                "entity_type": a.entity_type,
                "action": a.action,
                "actor_name": a.actor_name,
                "project_id": a.project_id,
                "project_name": a.project.name if a.project else None,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_activity
        ],
    }
