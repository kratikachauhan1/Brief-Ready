from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.transcript import (
    ImportedTranscriptDetail,
    ImportedTranscriptSummary,
    SuggestionActionResponse,
    TranscriptSuggestionApproveRequest,
    TranscriptSuggestionResponse,
    TranscriptSuggestionUpdateRequest,
    TranscriptTextImportRequest,
)
from app.services import transcript_service

router = APIRouter(prefix="/transcripts", tags=["transcripts"])


@router.get("", response_model=List[ImportedTranscriptSummary])
def list_transcripts(
    project_id: Optional[int] = Query(default=None),
    client_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[ImportedTranscriptSummary]:
    return transcript_service.list_imported_transcripts(
        db, project_id=project_id, client_id=client_id
    )


@router.post(
    "/import",
    response_model=ImportedTranscriptDetail,
    status_code=status.HTTP_201_CREATED,
)
async def import_transcript(
    file: UploadFile = File(...),
    project_id: int = Form(...),
    client_id: Optional[int] = Form(default=None),
    meeting_title: Optional[str] = Form(default=None),
    meeting_date: Optional[date] = Form(default=None),
    meeting_ref: Optional[str] = Form(default=None),
    title: Optional[str] = Form(default=None),
    participants: Optional[str] = Form(default=None),
    analyze: bool = Form(default=True),
    db: Session = Depends(get_db),
) -> ImportedTranscriptDetail:
    """Import a .txt, .docx, or .vtt transcript file and optionally run Gemini extraction."""
    raw_bytes = await file.read()
    try:
        return transcript_service.import_transcript_file(
            db=db,
            file_name=file.filename or "transcript.txt",
            file_bytes=raw_bytes,
            project_id=project_id,
            client_id=client_id,
            meeting_title=meeting_title,
            meeting_date=meeting_date,
            meeting_ref=meeting_ref,
            title=title,
            participants=participants,
            analyze=analyze,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/import-text",
    response_model=ImportedTranscriptDetail,
    status_code=status.HTTP_201_CREATED,
)
def import_pasted_transcript(
    payload: TranscriptTextImportRequest,
    db: Session = Depends(get_db),
) -> ImportedTranscriptDetail:
    """Import a pasted transcript (e.g. copied from extension) and run optional Gemini extraction."""
    clean_text = payload.text.strip()
    if not clean_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pasted transcript text cannot be empty.",
        )
    fallback_title = payload.title or payload.meeting_title or "Pasted Transcript"
    try:
        return transcript_service.import_transcript_file(
            db=db,
            file_name="pasted-transcript.txt",
            file_bytes=clean_text.encode("utf-8"),
            project_id=payload.project_id,
            client_id=payload.client_id,
            meeting_title=payload.meeting_title,
            meeting_date=payload.meeting_date,
            meeting_ref=payload.meeting_ref,
            title=fallback_title,
            participants=payload.participants,
            analyze=payload.analyze,
            file_format_override="pasted",
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{source_id}", response_model=ImportedTranscriptDetail)
def get_transcript(
    source_id: int,
    db: Session = Depends(get_db),
) -> ImportedTranscriptDetail:
    try:
        return transcript_service.get_transcript_detail(db, source_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{source_id}/extract", response_model=AnalysisResultSummary)
def re_extract_transcript(
    source_id: int,
    db: Session = Depends(get_db),
) -> AnalysisResultSummary:
    try:
        return transcript_service.extract_suggestions_for_source(db, source_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/suggestions/{suggestion_id}",
    response_model=TranscriptSuggestionResponse,
)
def edit_suggestion(
    suggestion_id: int,
    payload: TranscriptSuggestionUpdateRequest,
    db: Session = Depends(get_db),
) -> TranscriptSuggestionResponse:
    try:
        return transcript_service.update_suggestion(db, suggestion_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/suggestions/{suggestion_id}/approve",
    response_model=SuggestionActionResponse,
)
def approve_suggestion(
    suggestion_id: int,
    payload: Optional[TranscriptSuggestionApproveRequest] = None,
    db: Session = Depends(get_db),
) -> SuggestionActionResponse:
    try:
        return transcript_service.approve_suggestion(db, suggestion_id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/suggestions/{suggestion_id}/dismiss",
    response_model=SuggestionActionResponse,
)
def dismiss_suggestion(
    suggestion_id: int,
    db: Session = Depends(get_db),
) -> SuggestionActionResponse:
    try:
        return transcript_service.dismiss_suggestion(db, suggestion_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
