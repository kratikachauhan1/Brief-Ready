from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.pm import (
    ActivityEventResponse,
    ClientFeedbackCreate,
    ClientFeedbackResponse,
    ClientFeedbackUpdate,
    CommitmentCreate,
    CommitmentResponse,
    CommitmentUpdate,
    MilestoneCreate,
    MilestoneResponse,
    MilestoneUpdate,
    ProjectLinkCreate,
    ProjectLinkResponse,
    ProjectLinkUpdate,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
    WorkspaceResponse,
    WorkspaceUpdate,
)
from app.services import pm_service

router = APIRouter(tags=["project-management"])


# --- Workspace ---


@router.get("/workspace", response_model=WorkspaceResponse)
def get_workspace(db: Session = Depends(get_db)) -> WorkspaceResponse:
    return pm_service.get_workspace_response(db)


@router.patch("/workspace", response_model=WorkspaceResponse)
def update_workspace(
    payload: WorkspaceUpdate,
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    return pm_service.update_workspace(db, payload)


# --- Workspace-wide Tasks ---


@router.get("/tasks", response_model=List[TaskResponse])
def list_all_tasks(
    project_id: Optional[int] = Query(default=None),
    task_status: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    assignee_id: Optional[int] = Query(default=None),
    due_before: Optional[date] = Query(default=None),
    overdue: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[TaskResponse]:
    return pm_service.list_tasks(
        db,
        project_id=project_id,
        status=task_status,
        priority=priority,
        assignee_id=assignee_id,
        due_before=due_before,
        overdue=overdue,
        search=search,
    )


@router.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_workspace_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
) -> TaskResponse:
    if payload.project_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="project_id is required when creating a task.",
        )
    try:
        return pm_service.create_task(db, payload.project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_workspace_task(
    task_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
) -> TaskResponse:
    try:
        return pm_service.update_task(db, task_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/tasks/{task_id}", response_model=MessageResponse)
def delete_workspace_task(
    task_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        pm_service.delete_task(db, task_id)
        return MessageResponse(message="Task deleted.", id=task_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Project Milestones ---


@router.get("/projects/{project_id}/milestones", response_model=List[MilestoneResponse])
def list_milestones(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[MilestoneResponse]:
    try:
        return pm_service.list_milestones(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/milestones",
    response_model=MilestoneResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_milestone(
    project_id: int,
    payload: MilestoneCreate,
    db: Session = Depends(get_db),
) -> MilestoneResponse:
    try:
        return pm_service.create_milestone(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/milestones/{milestone_id}",
    response_model=MilestoneResponse,
)
def update_milestone(
    project_id: int,
    milestone_id: int,
    payload: MilestoneUpdate,
    db: Session = Depends(get_db),
) -> MilestoneResponse:
    try:
        return pm_service.update_milestone(db, project_id, milestone_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/projects/{project_id}/milestones/{milestone_id}",
    response_model=MessageResponse,
)
def delete_milestone(
    project_id: int,
    milestone_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        pm_service.delete_milestone(db, project_id, milestone_id)
        return MessageResponse(message="Milestone deleted.", id=milestone_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Project Tasks ---


@router.get("/projects/{project_id}/tasks", response_model=List[TaskResponse])
def list_project_tasks(
    project_id: int,
    task_status: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    overdue: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> List[TaskResponse]:
    return pm_service.list_tasks(
        db,
        project_id=project_id,
        status=task_status,
        priority=priority,
        overdue=overdue,
    )


@router.post(
    "/projects/{project_id}/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project_task(
    project_id: int,
    payload: TaskCreate,
    db: Session = Depends(get_db),
) -> TaskResponse:
    try:
        return pm_service.create_task(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/tasks/{task_id}",
    response_model=TaskResponse,
)
def update_project_task(
    project_id: int,
    task_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
) -> TaskResponse:
    try:
        return pm_service.update_task(db, task_id, payload, project_id=project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/projects/{project_id}/tasks/{task_id}",
    response_model=MessageResponse,
)
def delete_project_task(
    project_id: int,
    task_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        pm_service.delete_task(db, task_id, project_id=project_id)
        return MessageResponse(message="Task deleted.", id=task_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Client Feedback ---


@router.get(
    "/projects/{project_id}/feedback",
    response_model=List[ClientFeedbackResponse],
)
def list_feedback(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[ClientFeedbackResponse]:
    try:
        return pm_service.list_feedback(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/feedback",
    response_model=ClientFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_feedback(
    project_id: int,
    payload: ClientFeedbackCreate,
    db: Session = Depends(get_db),
) -> ClientFeedbackResponse:
    try:
        return pm_service.create_feedback(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/feedback/{feedback_id}",
    response_model=ClientFeedbackResponse,
)
def update_feedback(
    project_id: int,
    feedback_id: int,
    payload: ClientFeedbackUpdate,
    db: Session = Depends(get_db),
) -> ClientFeedbackResponse:
    try:
        return pm_service.update_feedback(db, project_id, feedback_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/projects/{project_id}/feedback/{feedback_id}",
    response_model=MessageResponse,
)
def delete_feedback(
    project_id: int,
    feedback_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        pm_service.delete_feedback(db, project_id, feedback_id)
        return MessageResponse(message="Feedback deleted.", id=feedback_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Decisions & Commitments ---


@router.get(
    "/projects/{project_id}/commitments",
    response_model=List[CommitmentResponse],
)
def list_commitments(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[CommitmentResponse]:
    try:
        return pm_service.list_commitments(db, project_id)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/commitments",
    response_model=CommitmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_commitment(
    project_id: int,
    payload: CommitmentCreate,
    db: Session = Depends(get_db),
) -> CommitmentResponse:
    try:
        return pm_service.create_commitment(db, project_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/commitments/{commitment_id}",
    response_model=CommitmentResponse,
)
def update_commitment(
    project_id: int,
    commitment_id: int,
    payload: CommitmentUpdate,
    db: Session = Depends(get_db),
) -> CommitmentResponse:
    try:
        return pm_service.update_commitment(db, project_id, commitment_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/projects/{project_id}/commitments/{commitment_id}",
    response_model=MessageResponse,
)
def delete_commitment(
    project_id: int,
    commitment_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        pm_service.delete_commitment(db, project_id, commitment_id)
        return MessageResponse(message="Commitment deleted.", id=commitment_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Documents & Links ---


@router.get("/projects/{project_id}/links", response_model=List[ProjectLinkResponse])
def list_project_links(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[ProjectLinkResponse]:
    try:
        return pm_service.list_project_links(db, project_id)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/links",
    response_model=ProjectLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project_link(
    project_id: int,
    payload: ProjectLinkCreate,
    db: Session = Depends(get_db),
) -> ProjectLinkResponse:
    try:
        return pm_service.create_project_link(db, project_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/projects/{project_id}/links/{link_id}",
    response_model=ProjectLinkResponse,
)
def update_project_link(
    project_id: int,
    link_id: int,
    payload: ProjectLinkUpdate,
    db: Session = Depends(get_db),
) -> ProjectLinkResponse:
    try:
        return pm_service.update_project_link(db, project_id, link_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/links/{link_id}", response_model=MessageResponse)
def delete_link(link_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    try:
        pm_service.delete_project_link(db, link_id)
        return MessageResponse(message="Link deleted.", id=link_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Activity History ---


@router.get(
    "/projects/{project_id}/activity",
    response_model=List[ActivityEventResponse],
)
def list_project_activity(
    project_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[ActivityEventResponse]:
    try:
        return pm_service.list_project_activity(db, project_id, limit=limit)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
