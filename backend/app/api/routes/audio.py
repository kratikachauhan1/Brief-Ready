from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.communication import AudioRecording
from app.schemas.common import MessageResponse
from app.schemas.communication import AudioRecordingDetail, AudioRecordingSummary
from app.schemas.extraction import AnalysisResultSummary
from app.services import audio_service, intelligence_service, workspace_service

router = APIRouter(prefix="/audio", tags=["audio-recordings"])


@router.get("", response_model=List[AudioRecordingSummary])
def list_recordings(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AudioRecordingSummary]:
    return audio_service.list_audio_recordings(db, project_id=project_id)


@router.post("/upload", response_model=AudioRecordingDetail, status_code=status.HTTP_201_CREATED)
async def upload_audio_recording(
    file: UploadFile = File(...),
    project_id: int = Form(...),
    title: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    meeting_id: Optional[int] = Form(default=None),
    auto_process: bool = Form(default=True),
    run_gemini: bool = Form(default=True),
    db: Session = Depends(get_db),
) -> AudioRecordingDetail:
    """Upload a client audio recording, validate & store it securely, and queue Whisper transcription."""
    max_bytes = settings.max_recording_upload_mb * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        chunks.append(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Audio file exceeds the {settings.max_recording_upload_mb} MB upload limit.",
            )
    raw_bytes = b"".join(chunks)
    try:
        detail, _is_dup = audio_service.create_audio_recording(
            db,
            project_id=project_id,
            filename=file.filename or "recording.wav",
            content_bytes=raw_bytes,
            title=title,
            description=description,
            meeting_id=meeting_id,
            auto_process=auto_process,
            run_gemini=run_gemini,
        )
        return detail
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{recording_id}", response_model=AudioRecordingDetail)
def get_recording(recording_id: int, db: Session = Depends(get_db)) -> AudioRecordingDetail:
    try:
        return audio_service.get_audio_recording_detail(db, recording_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{recording_id}/stream")
def stream_recording(recording_id: int, db: Session = Depends(get_db)):
    ws = workspace_service.get_current_workspace(db)
    rec = db.get(AudioRecording, recording_id)
    if not rec or rec.workspace_id != ws.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found.")
    try:
        path = audio_service.resolve_audio_path(rec.stored_filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file missing on disk.")
    return FileResponse(
        path=path,
        media_type=rec.content_type,
        headers={"Accept-Ranges": "bytes"},
    )


@router.get("/{recording_id}/download")
def download_recording(recording_id: int, db: Session = Depends(get_db)):
    ws = workspace_service.get_current_workspace(db)
    rec = db.get(AudioRecording, recording_id)
    if not rec or rec.workspace_id != ws.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found.")
    try:
        path = audio_service.resolve_audio_path(rec.stored_filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file missing on disk.")
    return FileResponse(
        path=path,
        media_type=rec.content_type,
        filename=rec.original_filename,
    )


@router.post("/{recording_id}/retry", response_model=AudioRecordingDetail)
def retry_recording(
    recording_id: int,
    run_gemini: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> AudioRecordingDetail:
    try:
        return audio_service.retry_audio_recording(db, recording_id, run_gemini=run_gemini)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{recording_id}/extract", response_model=AnalysisResultSummary)
def re_extract_recording(
    recording_id: int,
    db: Session = Depends(get_db),
) -> AnalysisResultSummary:
    try:
        detail = audio_service.get_audio_recording_detail(db, recording_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if not detail.source_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio recording has not been transcribed yet.",
        )
    analysis = intelligence_service.extract_intelligence_for_source(
        db, detail.source_id, mode="audio_recording"
    )
    intelligence_service.detect_changes_for_project(
        db, detail.project_id, focus_source_id=detail.source_id
    )
    return analysis


@router.delete("/{recording_id}", response_model=MessageResponse)
def delete_recording(recording_id: int, db: Session = Depends(get_db)) -> MessageResponse:
    try:
        audio_service.delete_audio_recording(db, recording_id)
        return MessageResponse(message="Audio recording deleted.", id=recording_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
