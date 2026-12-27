from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.communication import (
    WhatsAppImportDetail,
    WhatsAppImportSummary,
    WhatsAppPreviewResponse,
)
from app.schemas.extraction import AnalysisResultSummary
from app.services import whatsapp_service

router = APIRouter(prefix="/whatsapp", tags=["whatsapp-import"])


@router.get("", response_model=List[WhatsAppImportSummary])
def list_imports(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[WhatsAppImportSummary]:
    return whatsapp_service.list_whatsapp_imports(db, project_id=project_id)


@router.post("/preview", response_model=WhatsAppPreviewResponse)
async def preview_whatsapp_export(
    file: UploadFile = File(...),
    project_id: Optional[int] = Form(default=None),
    db: Session = Depends(get_db),
) -> WhatsAppPreviewResponse:
    """Parse and preview an exported WhatsApp .txt file before saving it."""
    raw_bytes = await file.read()
    try:
        return whatsapp_service.preview_whatsapp_file(
            db,
            file_name=file.filename or "chat.txt",
            file_bytes=raw_bytes,
            project_id=project_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/import", response_model=WhatsAppImportDetail, status_code=status.HTTP_201_CREATED)
async def import_whatsapp_export(
    file: UploadFile = File(...),
    project_id: int = Form(...),
    title: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    analyze: bool = Form(default=True),
    db: Session = Depends(get_db),
) -> WhatsAppImportDetail:
    """Import an exported WhatsApp .txt chat, prevent duplicates, and optionally run AI analysis."""
    raw_bytes = await file.read()
    try:
        return whatsapp_service.import_whatsapp_file(
            db,
            project_id=project_id,
            file_name=file.filename or "chat.txt",
            file_bytes=raw_bytes,
            title=title,
            description=description,
            analyze=analyze,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{import_id}", response_model=WhatsAppImportDetail)
def get_import(import_id: int, db: Session = Depends(get_db)) -> WhatsAppImportDetail:
    try:
        return whatsapp_service.get_whatsapp_import_detail(db, import_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{import_id}/analyze", response_model=AnalysisResultSummary)
def analyze_import(import_id: int, db: Session = Depends(get_db)) -> AnalysisResultSummary:
    try:
        return whatsapp_service.analyze_whatsapp_import(db, import_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{import_id}", response_model=MessageResponse)
def delete_import(import_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    try:
        whatsapp_service.delete_whatsapp_import(db, import_id)
        return MessageResponse(message="WhatsApp import deleted.", id=import_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
