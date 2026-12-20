from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.requirement import RequirementResponse
from app.schemas.review import (
    ClientQuestionCreateRequest,
    ClientQuestionResponse,
    ClientQuestionUpdateRequest,
    ConflictResolutionRequest,
    ProjectBriefApprovalRequest,
    ProjectBriefResponse,
    ProjectBriefUpdateRequest,
    ProjectChecklistResponse,
    ProjectChecklistUpdateRequest,
    RequirementApprovalRequest,
    RequirementUpdateRequest,
)
from app.services import review_service

router = APIRouter(prefix="/projects/{project_id}", tags=["review-and-brief"])


@router.patch(
    "/requirements/{requirement_id}",
    response_model=RequirementResponse,
)
def update_requirement(
    project_id: int,
    requirement_id: int,
    payload: RequirementUpdateRequest,
    db: Session = Depends(get_db),
) -> RequirementResponse:
    try:
        return review_service.update_requirement(db, project_id, requirement_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/requirements/{requirement_id}/resolve-conflict",
    response_model=RequirementResponse,
)
def resolve_conflict(
    project_id: int,
    requirement_id: int,
    payload: ConflictResolutionRequest,
    db: Session = Depends(get_db),
) -> RequirementResponse:
    try:
        return review_service.resolve_conflict(db, project_id, requirement_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/requirements/{requirement_id}/approve",
    response_model=RequirementResponse,
)
def approve_requirement(
    project_id: int,
    requirement_id: int,
    payload: RequirementApprovalRequest,
    db: Session = Depends(get_db),
) -> RequirementResponse:
    try:
        return review_service.approve_requirement(db, project_id, requirement_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/checklist", response_model=ProjectChecklistResponse)
def get_checklist(
    project_id: int,
    db: Session = Depends(get_db),
) -> ProjectChecklistResponse:
    try:
        return review_service.get_project_checklist_coverage(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put("/checklist", response_model=ProjectChecklistResponse)
def update_checklist(
    project_id: int,
    payload: ProjectChecklistUpdateRequest,
    db: Session = Depends(get_db),
) -> ProjectChecklistResponse:
    try:
        return review_service.update_project_checklist(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/questions", response_model=List[ClientQuestionResponse])
def list_questions(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[ClientQuestionResponse]:
    try:
        return review_service.list_questions(db, project_id)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/questions/generate", response_model=List[ClientQuestionResponse])
def generate_questions(
    project_id: int,
    db: Session = Depends(get_db),
) -> List[ClientQuestionResponse]:
    try:
        return review_service.generate_client_questions(db, project_id)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/questions",
    response_model=ClientQuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    project_id: int,
    payload: ClientQuestionCreateRequest,
    db: Session = Depends(get_db),
) -> ClientQuestionResponse:
    try:
        return review_service.create_question(db, project_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/questions/{question_id}", response_model=ClientQuestionResponse)
def update_question(
    project_id: int,
    question_id: int,
    payload: ClientQuestionUpdateRequest,
    db: Session = Depends(get_db),
) -> ClientQuestionResponse:
    try:
        return review_service.update_question(db, project_id, question_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/questions/{question_id}", response_model=MessageResponse)
def delete_question(
    project_id: int,
    question_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        review_service.delete_question(db, project_id, question_id)
        return MessageResponse(message="Question deleted.", id=question_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/brief", response_model=ProjectBriefResponse)
def get_brief(
    project_id: int,
    db: Session = Depends(get_db),
) -> ProjectBriefResponse:
    try:
        return review_service.get_project_brief(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/brief", response_model=ProjectBriefResponse)
def update_brief(
    project_id: int,
    payload: ProjectBriefUpdateRequest,
    db: Session = Depends(get_db),
) -> ProjectBriefResponse:
    try:
        return review_service.update_project_brief(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/brief/approve", response_model=ProjectBriefResponse)
def approve_brief(
    project_id: int,
    payload: ProjectBriefApprovalRequest,
    db: Session = Depends(get_db),
) -> ProjectBriefResponse:
    try:
        return review_service.approve_project_brief(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/brief/pdf")
def download_brief_pdf(
    project_id: int,
    db: Session = Depends(get_db),
):
    try:
        pdf_bytes = review_service.export_brief_pdf(db, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="briefready-project-{project_id}.pdf"'
        },
    )
