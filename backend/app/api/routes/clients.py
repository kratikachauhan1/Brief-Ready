from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.pm import (
    ClientCreate,
    ClientDetail,
    ClientSummary,
    ClientUpdate,
    ProjectLinkCreate,
    ProjectLinkResponse,
)
from app.services import pm_service

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=List[ClientSummary])
def list_clients(
    search: Optional[str] = Query(default=None, description="Filter by name, company, or email"),
    db: Session = Depends(get_db),
) -> List[ClientSummary]:
    return pm_service.list_clients(db, search=search)


@router.post("", response_model=ClientSummary, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreate,
    db: Session = Depends(get_db),
) -> ClientSummary:
    return pm_service.create_client(db, payload)


@router.get("/{client_id}", response_model=ClientDetail)
def get_client(client_id: int, db: Session = Depends(get_db)) -> ClientDetail:
    try:
        return pm_service.get_client_detail(db, client_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/{client_id}", response_model=ClientSummary)
def update_client(
    client_id: int,
    payload: ClientUpdate,
    db: Session = Depends(get_db),
) -> ClientSummary:
    try:
        return pm_service.update_client(db, client_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{client_id}", response_model=MessageResponse)
def delete_client(client_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    try:
        pm_service.delete_client(db, client_id)
        return MessageResponse(message="Client deleted successfully.", id=client_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{client_id}/links",
    response_model=ProjectLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_client_link(
    client_id: int,
    payload: ProjectLinkCreate,
    db: Session = Depends(get_db),
) -> ProjectLinkResponse:
    try:
        return pm_service.create_client_link(db, client_id, payload)  # type: ignore[return-value]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
