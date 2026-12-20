from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.meeting import MeetingCreate, MeetingResponse, MeetingUpdate
from app.services import meeting_service

router = APIRouter(prefix="/meetings", tags=["meetings"])


@router.get("", response_model=List[MeetingResponse])
def list_meetings(
    project_id: Optional[int] = Query(default=None),
    client_id: Optional[int] = Query(default=None),
    meeting_status: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> List[MeetingResponse]:
    return meeting_service.list_meetings(
        db, project_id=project_id, client_id=client_id, status=meeting_status
    )


@router.post("", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
def schedule_meeting(
    payload: MeetingCreate,
    db: Session = Depends(get_db),
) -> MeetingResponse:
    try:
        return meeting_service.schedule_meeting(db, payload)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.get("/{meeting_id}", response_model=MeetingResponse)
def get_meeting(meeting_id: int, db: Session = Depends(get_db)) -> MeetingResponse:
    try:
        return meeting_service.get_meeting(db, meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{meeting_id}/refresh-link", response_model=MeetingResponse)
def refresh_meeting_link(
    meeting_id: int,
    db: Session = Depends(get_db),
) -> MeetingResponse:
    try:
        return meeting_service.refresh_meeting_link(db, meeting_id)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.patch("/{meeting_id}", response_model=MeetingResponse)
def update_meeting(
    meeting_id: int,
    payload: MeetingUpdate,
    db: Session = Depends(get_db),
) -> MeetingResponse:
    try:
        return meeting_service.update_meeting(db, meeting_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{meeting_id}", response_model=MessageResponse)
def delete_meeting(meeting_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    try:
        meeting_service.delete_meeting(db, meeting_id)
        return MessageResponse(message="Meeting deleted.", id=meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
