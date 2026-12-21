from datetime import date
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.approval import Approval
from app.models.client import Client
from app.models.project import Project
from app.models.project_management import ClientFeedback, Commitment, Milestone, ProjectLink, Task
from app.models.requirement import Requirement
from app.models.source import Source
from app.schemas.common import DashboardStats
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.project import ProjectCreate, ProjectDetail, ProjectSummary, ProjectUpdate
from app.schemas.source import SourceCreate, SourceResponse
from app.services import ai_extraction, workspace_service

ACTIVE_FEEDBACK_STATUSES = {
    "new_feedback",
    "under_review",
    "changes_required",
    "waiting_for_client",
}


def list_projects(
    db: Session,
    search: Optional[str] = None,
    project_type: Optional[str] = None,
    client_id: Optional[int] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
) -> List[ProjectSummary]:
    ws = workspace_service.get_current_workspace(db)
    stmt = (
        select(Project)
        .options(selectinload(Project.client))
        .where(workspace_service.project_workspace_filter(Project, ws.id))
        .order_by(Project.updated_at.desc(), Project.id.desc())
    )
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Project.name.ilike(pattern)
            | Project.description.ilike(pattern)
            | Project.project_type.ilike(pattern)
        )
    if project_type and project_type.lower() != "all":
        stmt = stmt.where(Project.project_type == project_type)
    if client_id is not None:
        stmt = stmt.where(Project.client_id == client_id)
    if status and status.lower() != "all":
        stmt = stmt.where(Project.status == status)
    if priority and priority.lower() != "all":
        stmt = stmt.where(Project.priority == priority)

    projects = list(db.scalars(stmt).all())
    if not projects:
        return []

    project_ids = [p.id for p in projects]
    today = date.today()

    source_counts = dict(
        db.execute(
            select(Source.project_id, func.count(Source.id))
            .where(Source.project_id.in_(project_ids))
            .group_by(Source.project_id)
        ).all()
    )
    req_rows = db.execute(
        select(
            Requirement.project_id,
            func.count(Requirement.id),
            func.count(Requirement.id).filter(Requirement.is_missing_info.is_(True)),
            func.count(Requirement.id).filter(Requirement.has_conflict.is_(True)),
        )
        .where(Requirement.project_id.in_(project_ids))
        .group_by(Requirement.project_id)
    ).all()
    req_map = {pid: (tot, miss, conf) for pid, tot, miss, conf in req_rows}

    approval_counts = dict(
        db.execute(
            select(Approval.project_id, func.count(Approval.id))
            .where(Approval.project_id.in_(project_ids))
            .group_by(Approval.project_id)
        ).all()
    )
    task_rows = db.execute(
        select(
            Task.project_id,
            func.count(Task.id),
            func.count(Task.id).filter(Task.status == "completed"),
            func.count(Task.id).filter(
                Task.due_date.is_not(None),
                Task.due_date < today,
                Task.status != "completed",
            ),
        )
        .where(Task.project_id.in_(project_ids))
        .group_by(Task.project_id)
    ).all()
    task_map = {pid: (tot, done, over) for pid, tot, done, over in task_rows}

    ms_rows = db.execute(
        select(
            Milestone.project_id,
            func.count(Milestone.id),
            func.count(Milestone.id).filter(Milestone.status == "completed"),
        )
        .where(Milestone.project_id.in_(project_ids))
        .group_by(Milestone.project_id)
    ).all()
    ms_map = {pid: (tot, done) for pid, tot, done in ms_rows}

    fb_counts = dict(
        db.execute(
            select(ClientFeedback.project_id, func.count(ClientFeedback.id))
            .where(
                ClientFeedback.project_id.in_(project_ids),
                ClientFeedback.status.in_(ACTIVE_FEEDBACK_STATUSES),
            )
            .group_by(ClientFeedback.project_id)
        ).all()
    )

    out: List[ProjectSummary] = []
    for p in projects:
        rtot, rmiss, rconf = req_map.get(p.id, (0, 0, 0))
        ttot, tdone, tover = task_map.get(p.id, (0, 0, 0))
        mtot, mdone = ms_map.get(p.id, (0, 0))
        out.append(
            ProjectSummary(
                id=p.id,
                workspace_id=p.workspace_id,
                client_id=p.client_id,
                client_name=p.client.name if p.client else None,
                owner_id=p.owner_id,
                name=p.name,
                project_type=p.project_type,
                description=p.description,
                status=p.status,
                priority=p.priority,
                start_date=p.start_date,
                target_end_date=p.target_end_date,
                budget=p.budget,
                currency=p.currency,
                source_count=source_counts.get(p.id, 0),
                requirement_count=rtot,
                missing_info_count=rmiss,
                conflict_count=rconf,
                approval_count=approval_counts.get(p.id, 0),
                task_count=ttot,
                completed_task_count=tdone,
                overdue_task_count=tover,
                milestone_count=mtot,
                completed_milestone_count=mdone,
                pending_feedback_count=fb_counts.get(p.id, 0),
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
        )
    return out


def get_project_detail(db: Session, project_id: int) -> Optional[ProjectDetail]:
    ws = workspace_service.get_current_workspace(db)
    stmt = (
        select(Project)
        .options(
            selectinload(Project.client),
            selectinload(Project.sources),
            selectinload(Project.requirements).selectinload(
                Requirement.evidence_references
            ),
            selectinload(Project.requirements).selectinload(
                Requirement.history_entries
            ),
            selectinload(Project.questions),
            selectinload(Project.approvals),
        )
        .where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    project = db.scalar(stmt)
    if not project:
        return None

    today = date.today()
    detail = ProjectDetail.model_validate(project)
    detail.client_name = project.client.name if project.client else None
    detail.task_count = (
        db.scalar(select(func.count(Task.id)).where(Task.project_id == project.id)) or 0
    )
    detail.completed_task_count = (
        db.scalar(
            select(func.count(Task.id)).where(
                Task.project_id == project.id, Task.status == "completed"
            )
        )
        or 0
    )
    detail.overdue_task_count = (
        db.scalar(
            select(func.count(Task.id)).where(
                Task.project_id == project.id,
                Task.due_date.is_not(None),
                Task.due_date < today,
                Task.status != "completed",
            )
        )
        or 0
    )
    detail.milestone_count = (
        db.scalar(
            select(func.count(Milestone.id)).where(Milestone.project_id == project.id)
        )
        or 0
    )
    detail.completed_milestone_count = (
        db.scalar(
            select(func.count(Milestone.id)).where(
                Milestone.project_id == project.id, Milestone.status == "completed"
            )
        )
        or 0
    )
    detail.pending_feedback_count = (
        db.scalar(
            select(func.count(ClientFeedback.id)).where(
                ClientFeedback.project_id == project.id,
                ClientFeedback.status.in_(ACTIVE_FEEDBACK_STATUSES),
            )
        )
        or 0
    )
    detail.open_commitment_count = (
        db.scalar(
            select(func.count(Commitment.id)).where(
                Commitment.project_id == project.id, Commitment.status == "open"
            )
        )
        or 0
    )
    detail.link_count = (
        db.scalar(
            select(func.count(ProjectLink.id)).where(
                ProjectLink.project_id == project.id
            )
        )
        or 0
    )
    return detail


def create_project(db: Session, payload: ProjectCreate) -> ProjectDetail:
    user, ws = workspace_service.ensure_default_user_and_workspace(db)

    if payload.client_id is not None:
        client = db.scalar(
            select(Client).where(
                Client.id == payload.client_id, Client.workspace_id == ws.id
            )
        )
        if not client:
            raise ValueError(f"Client {payload.client_id} not found.")

    clean_conversation = (
        payload.initial_conversation.strip()
        if payload.initial_conversation and payload.initial_conversation.strip()
        else None
    )

    project = Project(
        workspace_id=ws.id,
        client_id=payload.client_id,
        owner_id=user.id,
        name=payload.name.strip(),
        project_type=payload.project_type.strip(),
        description=payload.description.strip() if payload.description else None,
        status=payload.status if payload.status != "planning" or not clean_conversation else "source_added",
        priority=payload.priority,
        start_date=payload.start_date,
        target_end_date=payload.target_end_date,
        budget=payload.budget,
        currency=payload.currency.strip().upper() or "USD",
    )
    db.add(project)
    db.flush()

    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="project",
        entity_id=project.id,
        action="created",
        summary=f"Created project '{project.name}'.",
    )

    created_source_id: Optional[int] = None
    if clean_conversation:
        source_title = (
            payload.conversation_title.strip()
            if payload.conversation_title and payload.conversation_title.strip()
            else f"{project.name} - Initial Conversation"
        )
        source = Source(
            project_id=project.id,
            title=source_title,
            source_type=payload.source_type.strip() or "manual_conversation",
            participants=payload.participants.strip() if payload.participants else None,
            raw_content=clean_conversation,
        )
        db.add(source)
        db.flush()
        created_source_id = source.id
        workspace_service.log_activity(
            db,
            workspace_id=ws.id,
            project_id=project.id,
            client_id=project.client_id,
            entity_type="source",
            entity_id=source.id,
            action="created",
            summary=f"Saved initial source '{source.title}'.",
        )

    db.commit()

    latest_analysis: Optional[AnalysisResultSummary] = None
    if created_source_id is not None and payload.analyze_initial:
        latest_analysis = ai_extraction.analyze_source(
            db=db,
            project_id=project.id,
            source_id=created_source_id,
        )

    detail = get_project_detail(db, project.id)
    assert detail is not None
    detail.latest_analysis = latest_analysis
    return detail


def update_project(
    db: Session, project_id: int, payload: ProjectUpdate
) -> Optional[ProjectDetail]:
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        return None

    updates = payload.model_dump(exclude_unset=True)
    if "client_id" in updates and updates["client_id"] is not None:
        client = db.scalar(
            select(Client).where(
                Client.id == updates["client_id"], Client.workspace_id == ws.id
            )
        )
        if not client:
            raise ValueError(f"Client {updates['client_id']} not found.")

    prev_status = project.status
    for field_name, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        if field_name == "currency" and isinstance(value, str):
            value = value.upper() or "USD"
        setattr(project, field_name, value)

    project.updated_at = utc_now()
    summary = (
        f"Project '{project.name}' status changed from {prev_status.replace('_', ' ')} to {project.status.replace('_', ' ')}."
        if project.status != prev_status
        else f"Updated project '{project.name}'."
    )
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="project",
        entity_id=project.id,
        action="status_changed" if project.status != prev_status else "updated",
        summary=summary,
    )
    db.commit()
    return get_project_detail(db, project.id)


def delete_project(db: Session, project_id: int) -> bool:
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        return False
    db.delete(project)
    db.commit()
    return True


def add_source_to_project(
    db: Session, project_id: int, payload: SourceCreate
) -> Optional[Tuple[SourceResponse, Optional[AnalysisResultSummary]]]:
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        return None

    clean_ext_ref = payload.external_ref.strip() if payload.external_ref and payload.external_ref.strip() else None
    if clean_ext_ref:
        existing = db.scalar(
            select(Source).where(
                Source.project_id == project.id,
                Source.external_ref == clean_ext_ref,
            )
        )
        if existing is not None:
            raise FileExistsError(
                f"A source with reference '{clean_ext_ref}' already exists in this project."
            )

    source = Source(
        project_id=project.id,
        title=payload.title.strip(),
        source_type=payload.source_type.strip() or "manual_conversation",
        participants=payload.participants.strip() if payload.participants else None,
        raw_content=payload.raw_content.strip(),
        external_ref=clean_ext_ref,
    )
    db.add(source)
    db.flush()

    if project.status == "draft":
        project.status = "source_added"
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="source",
        entity_id=source.id,
        action="created",
        summary=f"Added {source.source_type.replace('_', ' ')} source '{source.title}'.",
    )

    db.commit()
    db.refresh(source)

    analysis: Optional[AnalysisResultSummary] = None
    if payload.analyze:
        analysis = ai_extraction.analyze_source(
            db=db,
            project_id=project.id,
            source_id=source.id,
        )

    response = SourceResponse.model_validate(source)
    response.analysis = analysis
    return response, analysis


def list_project_sources(db: Session, project_id: int) -> Optional[List[Source]]:
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        return None

    stmt = (
        select(Source)
        .where(Source.project_id == project_id)
        .order_by(Source.created_at.desc(), Source.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_dashboard_stats(db: Session) -> DashboardStats:
    ws = workspace_service.get_current_workspace(db)
    ws_filter = workspace_service.project_workspace_filter(Project, ws.id)
    ws_project_ids = select(Project.id).where(ws_filter)

    total_projects = db.scalar(select(func.count(Project.id)).where(ws_filter)) or 0
    total_sources = db.scalar(
        select(func.count(Source.id)).where(Source.project_id.in_(ws_project_ids))
    ) or 0
    requirements_extracted = db.scalar(
        select(func.count(Requirement.id)).where(Requirement.project_id.in_(ws_project_ids))
    ) or 0
    missing_information = db.scalar(
        select(func.count(Requirement.id)).where(
            Requirement.project_id.in_(ws_project_ids),
            Requirement.is_missing_info.is_(True),
        )
    ) or 0
    conflicts_detected = db.scalar(
        select(func.count(Requirement.id)).where(
            Requirement.project_id.in_(ws_project_ids),
            Requirement.has_conflict.is_(True),
        )
    ) or 0
    pending_approvals = db.scalar(
        select(func.count(Approval.id)).where(
            Approval.project_id.in_(ws_project_ids),
            Approval.decision == "pending",
        )
    ) or 0

    return DashboardStats(
        total_projects=total_projects,
        total_sources=total_sources,
        requirements_extracted=requirements_extracted,
        missing_information=missing_information,
        conflicts_detected=conflicts_detected,
        pending_approvals=pending_approvals,
    )
