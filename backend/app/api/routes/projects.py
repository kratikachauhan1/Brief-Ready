from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.project import (
    ProjectCreate,
    ProjectDetail,
    ProjectSummary,
    ProjectUpdate,
)
from app.schemas.source import SourceCreate, SourceResponse
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=List[ProjectSummary])
def list_projects(
    search: Optional[str] = Query(default=None, description="Filter by name, type, or description"),
    project_type: Optional[str] = Query(default=None, description="Filter by exact project type"),
    db: Session = Depends(get_db),
) -> List[ProjectSummary]:
    """List saved projects with real aggregate counts."""
    return project_service.list_projects(db, search=search, project_type=project_type)


@router.post("", response_model=ProjectDetail, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
) -> ProjectDetail:
    """Create a project and optionally save its initial client conversation."""
    return project_service.create_project(db, payload)  # type: ignore[return-value]


@router.get("/{project_id}", response_model=ProjectDetail)
def get_project(project_id: int, db: Session = Depends(get_db)) -> ProjectDetail:
    """Fetch full details for a single project, including sources and records."""
    project = project_service.get_project_detail(db, project_id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found.",
        )
    return project  # type: ignore[return-value]


@router.patch("/{project_id}", response_model=ProjectDetail)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ProjectDetail:
    """Update editable metadata on an existing project."""
    project = project_service.update_project(db, project_id, payload)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found.",
        )
    return project  # type: ignore[return-value]


@router.delete("/{project_id}", response_model=MessageResponse)
def delete_project(project_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    """Delete a project and cascade delete its related records."""
    deleted = project_service.delete_project(db, project_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found.",
        )
    return MessageResponse(message="Project deleted successfully.", id=project_id)


@router.get("/{project_id}/sources", response_model=List[SourceResponse])
def list_sources(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[SourceResponse]:
    """List saved source conversations for a project."""
    sources = project_service.list_project_sources(db, project_id)
    if sources is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found.",
        )
    return sources  # type: ignore[return-value]


@router.post(
    "/{project_id}/sources",
    response_model=SourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_source(
    project_id: int,
    payload: SourceCreate,
    db: Session = Depends(get_db),
) -> SourceResponse:
    """Save a manual client conversation or meeting note to a project."""
    source = project_service.add_source_to_project(db, project_id, payload)
    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found.",
        )
    return source  # type: ignore[return-value]
