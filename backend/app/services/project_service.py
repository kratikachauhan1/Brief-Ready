from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.approval import Approval
from app.models.project import Project
from app.models.requirement import Requirement
from app.models.source import Source
from app.schemas.common import DashboardStats
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.project import ProjectCreate, ProjectDetail, ProjectSummary, ProjectUpdate
from app.schemas.source import SourceCreate, SourceResponse
from app.services import ai_extraction


def _build_project_summary(db: Session, project: Project) -> ProjectSummary:
    source_count = db.scalar(
        select(func.count(Source.id)).where(Source.project_id == project.id)
    ) or 0
    requirement_count = db.scalar(
        select(func.count(Requirement.id)).where(Requirement.project_id == project.id)
    ) or 0
    missing_info_count = db.scalar(
        select(func.count(Requirement.id)).where(
            Requirement.project_id == project.id,
            Requirement.is_missing_info.is_(True),
        )
    ) or 0
    conflict_count = db.scalar(
        select(func.count(Requirement.id)).where(
            Requirement.project_id == project.id,
            Requirement.has_conflict.is_(True),
        )
    ) or 0
    approval_count = db.scalar(
        select(func.count(Approval.id)).where(Approval.project_id == project.id)
    ) or 0

    return ProjectSummary(
        id=project.id,
        name=project.name,
        project_type=project.project_type,
        description=project.description,
        status=project.status,
        source_count=source_count,
        requirement_count=requirement_count,
        missing_info_count=missing_info_count,
        conflict_count=conflict_count,
        approval_count=approval_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def list_projects(
    db: Session,
    search: Optional[str] = None,
    project_type: Optional[str] = None,
) -> List[ProjectSummary]:
    stmt = select(Project).order_by(Project.updated_at.desc(), Project.id.desc())
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Project.name.ilike(pattern)
            | Project.description.ilike(pattern)
            | Project.project_type.ilike(pattern)
        )
    if project_type and project_type.lower() != "all":
        stmt = stmt.where(Project.project_type == project_type)

    projects = db.scalars(stmt).all()
    return [_build_project_summary(db, project) for project in projects]


def get_project_detail(db: Session, project_id: int) -> Optional[Project]:
    stmt = (
        select(Project)
        .options(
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
        .where(Project.id == project_id)
    )
    return db.scalar(stmt)


def create_project(db: Session, payload: ProjectCreate) -> ProjectDetail:
    clean_conversation = (
        payload.initial_conversation.strip()
        if payload.initial_conversation and payload.initial_conversation.strip()
        else None
    )

    project = Project(
        name=payload.name.strip(),
        project_type=payload.project_type.strip(),
        description=payload.description.strip() if payload.description else None,
        status="source_added" if clean_conversation else "draft",
    )
    db.add(project)
    db.flush()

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

    db.commit()

    latest_analysis: Optional[AnalysisResultSummary] = None
    if created_source_id is not None and payload.analyze_initial:
        latest_analysis = ai_extraction.analyze_source(
            db=db,
            project_id=project.id,
            source_id=created_source_id,
        )

    detail_orm = get_project_detail(db, project.id)
    detail = ProjectDetail.model_validate(detail_orm)
    detail.latest_analysis = latest_analysis
    return detail


def update_project(
    db: Session, project_id: int, payload: ProjectUpdate
) -> Optional[Project]:
    project = db.get(Project, project_id)
    if not project:
        return None

    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(project, field_name, value)

    project.updated_at = utc_now()
    db.commit()
    return get_project_detail(db, project.id)


def delete_project(db: Session, project_id: int) -> bool:
    project = db.get(Project, project_id)
    if not project:
        return False
    db.delete(project)
    db.commit()
    return True


def add_source_to_project(
    db: Session, project_id: int, payload: SourceCreate
) -> Optional[Tuple[SourceResponse, Optional[AnalysisResultSummary]]]:
    project = db.get(Project, project_id)
    if not project:
        return None

    source = Source(
        project_id=project.id,
        title=payload.title.strip(),
        source_type=payload.source_type.strip() or "manual_conversation",
        participants=payload.participants.strip() if payload.participants else None,
        raw_content=payload.raw_content.strip(),
        external_ref=payload.external_ref.strip() if payload.external_ref else None,
    )
    db.add(source)

    if project.status == "draft":
        project.status = "source_added"
    project.updated_at = utc_now()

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
    project = db.get(Project, project_id)
    if not project:
        return None

    stmt = (
        select(Source)
        .where(Source.project_id == project_id)
        .order_by(Source.created_at.desc(), Source.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_dashboard_stats(db: Session) -> DashboardStats:
    total_projects = db.scalar(select(func.count(Project.id))) or 0
    total_sources = db.scalar(select(func.count(Source.id))) or 0
    requirements_extracted = db.scalar(select(func.count(Requirement.id))) or 0
    missing_information = db.scalar(
        select(func.count(Requirement.id)).where(Requirement.is_missing_info.is_(True))
    ) or 0
    conflicts_detected = db.scalar(
        select(func.count(Requirement.id)).where(Requirement.has_conflict.is_(True))
    ) or 0
    pending_approvals = db.scalar(
        select(func.count(Approval.id)).where(Approval.decision == "pending")
    ) or 0

    return DashboardStats(
        total_projects=total_projects,
        total_sources=total_sources,
        requirements_extracted=requirements_extracted,
        missing_information=missing_information,
        conflicts_detected=conflicts_detected,
        pending_approvals=pending_approvals,
    )
