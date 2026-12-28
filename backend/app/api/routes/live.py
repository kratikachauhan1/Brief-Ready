from __future__ import annotations

import asyncio
import logging
from typing import List, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.db.session import get_db
from app.models.live import TranscriptChunk
from app.models.meeting import Meeting
from app.models.workspace import User, Workspace
from app.schemas.common import MessageResponse
from app.schemas.live import (
    ExtensionDeviceSummary,
    ExtensionWhoamiResponse,
    MeetingTranscriptStateResponse,
    PairExtensionRequest,
    PairExtensionResponse,
    PairingCodeResponse,
    RecordingUploadResponse,
    TranscriptionConfigResponse,
    TranscriptionJobStatusResponse,
)
from app.schemas.meeting import MeetingResponse
from app.services import live_transcription, meeting_service, whisper_bootstrap, whisper_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["transcription-and-extension"])


def _extract_bearer(auth_header: Optional[str]) -> Optional[str]:
    if not auth_header:
        return None
    parts = auth_header.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def _require_ext_token(db: Session, authorization: Optional[str]):
    token_row = live_transcription.verify_extension_token(db, _extract_bearer(authorization))
    if not token_row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked extension token. Pair the extension again in BriefReady.",
        )
    return token_row


@router.get("/transcription/config", response_model=TranscriptionConfigResponse)
def get_transcription_config() -> TranscriptionConfigResponse:
    """Expose non-secret transcription provider (Groq / Faster-Whisper) and Gemini readiness."""
    provider = (settings.stt_provider or "groq").strip().lower()
    groq_ok = bool((settings.groq_api_key or "").strip())
    fw_ok = settings.local_whisper_enabled and whisper_service.is_faster_whisper_installed()
    device, compute_type = (
        whisper_bootstrap.detect_compute_device(settings.whisper_device)
        if settings.local_whisper_enabled
        else ("disabled", "cloud")
    )
    is_groq = provider == "groq"
    return TranscriptionConfigResponse(
        mode="post_meeting",
        stt_provider=provider,
        stt_model=settings.groq_whisper_model if is_groq else settings.whisper_model,
        stt_configured=groq_ok if is_groq else fw_ok,
        groq_configured=groq_ok,
        groq_model=settings.groq_whisper_model,
        groq_max_file_mb=settings.groq_max_file_mb,
        faster_whisper_installed=fw_ok,
        whisper_device=device,
        whisper_compute_type=compute_type,
        language=(settings.groq_language or "auto") if is_groq else (settings.whisper_language or "auto"),
        gemini_configured=bool(settings.gemini_api_key),
        gemini_model=settings.gemini_model,
        max_minutes_per_meeting=settings.stt_max_minutes_per_meeting,
        max_recording_upload_mb=settings.max_recording_upload_mb,
        estimated_usd_per_minute=0.0,
        estimated_usd_per_hour=0.0,
    )


@router.get("/transcription/model/status")
def get_whisper_model_status() -> dict:
    """Return real local Faster-Whisper package, device, disk, and cache status."""
    return whisper_bootstrap.get_model_status()


@router.post("/transcription/model/prepare")
def prepare_whisper_model() -> dict:
    """Start non-blocking local download & verification of the pinned Faster-Whisper model."""
    return whisper_bootstrap.start_background_prepare(verify_load=True)


# --- Extension Pairing & Devices ---


@router.post("/extension/pairing-code", response_model=PairingCodeResponse)
def create_pairing_code(db: Session = Depends(get_db)) -> PairingCodeResponse:
    rec = live_transcription.create_pairing_code(db)
    return PairingCodeResponse(code=rec.code, expires_at=rec.expires_at)


@router.post("/extension/pair", response_model=PairExtensionResponse)
def pair_extension(
    payload: PairExtensionRequest,
    db: Session = Depends(get_db),
) -> PairExtensionResponse:
    try:
        raw_token, row = live_transcription.exchange_pairing_code(
            db, code=payload.code, label=payload.label
        )
        ws = db.get(Workspace, row.workspace_id)
        user = db.get(User, row.user_id)
        return PairExtensionResponse(
            token=raw_token,
            device_id=row.id,
            label=row.label,
            workspace_id=row.workspace_id,
            workspace_name=ws.name if ws else None,
            account_email=user.email if user else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/extension/whoami", response_model=ExtensionWhoamiResponse)
def extension_whoami(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> ExtensionWhoamiResponse:
    """Verify extension pairing token and return connected workspace/account details."""
    token_row = _require_ext_token(db, authorization)
    ws = db.get(Workspace, token_row.workspace_id)
    user = db.get(User, token_row.user_id)
    provider = (settings.stt_provider or "groq").strip().lower()
    groq_ok = bool((settings.groq_api_key or "").strip())
    return ExtensionWhoamiResponse(
        paired=True,
        device_id=token_row.id,
        device_label=token_row.label,
        workspace_id=token_row.workspace_id,
        workspace_name=ws.name if ws else "Local Workspace",
        workspace_slug=ws.slug if ws else "personal",
        account_email=user.email if user else "local@briefready.app",
        stt_provider=provider,
        stt_model=settings.groq_whisper_model if provider == "groq" else settings.whisper_model,
        groq_configured=groq_ok,
        faster_whisper_installed=whisper_service.is_faster_whisper_installed(),
        whisper_model=settings.whisper_model,
        gemini_configured=bool(settings.gemini_api_key),
    )


@router.get("/extension/devices", response_model=List[ExtensionDeviceSummary])
def list_extension_devices(db: Session = Depends(get_db)) -> List[ExtensionDeviceSummary]:
    return live_transcription.list_extension_devices(db)  # type: ignore[return-value]


@router.delete("/extension/devices/{device_id}", response_model=MessageResponse)
def revoke_extension_device(
    device_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    try:
        live_transcription.revoke_extension_device(db, device_id)
        return MessageResponse(message="Extension device revoked.", id=device_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/extension/meetings", response_model=List[MeetingResponse])
def list_meetings_for_extension(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> List[MeetingResponse]:
    """Authenticated list of workspace meetings for the paired Chrome extension."""
    token_row = _require_ext_token(db, authorization)
    rows = list(
        db.scalars(
            select(Meeting)
            .options(selectinload(Meeting.client), selectinload(Meeting.project))
            .where(Meeting.workspace_id == token_row.workspace_id)
            .order_by(Meeting.start_time.desc(), Meeting.id.desc())
            .limit(40)
        ).all()
    )
    return [meeting_service._to_response(m) for m in rows]


# --- Post-Meeting Recording Upload & Transcription Processing ---


async def _read_upload_capped(file: UploadFile, max_mb: int) -> bytes:
    """Read uploaded audio up to max_mb + 1 bytes to guard memory on oversized uploads."""
    max_bytes = max_mb * 1024 * 1024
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
                detail=f"Recording exceeds max upload size ({max_mb} MB).",
            )
    return b"".join(chunks)


async def _handle_upload_recording(
    *,
    db: Session,
    meeting: Meeting,
    file: UploadFile,
    client_upload_id: Optional[str],
    duration_seconds: Optional[float],
    run_gemini: bool,
) -> RecordingUploadResponse:
    provider = (settings.stt_provider or "groq").strip().lower()
    if provider == "faster-whisper" and not settings.local_whisper_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Local Faster-Whisper audio transcription is disabled on this hosted deployment. "
                "Configure STT_PROVIDER=groq with GROQ_API_KEY, or use Manual Transcript Import instead."
            ),
        )
    raw_bytes = await _read_upload_capped(file, settings.max_recording_upload_mb)
    try:
        meta, is_dup = whisper_service.save_uploaded_recording(
            db,
            meeting,
            filename=file.filename or "recording.wav",
            content_bytes=raw_bytes,
            client_upload_id=client_upload_id,
            duration_seconds=duration_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not is_dup:
        meta = whisper_service.start_transcription_job(meeting.id, run_gemini=run_gemini)

    groq_ok = bool((settings.groq_api_key or "").strip())
    fw_ok = whisper_service.is_faster_whisper_installed()
    stt_ok = groq_ok if provider == "groq" else fw_ok
    if is_dup:
        msg = "Duplicate upload detected — returning existing transcription job status."
    elif provider == "groq":
        msg = (
            f"Recording uploaded and queued for Groq Whisper ({settings.groq_whisper_model}) transcription."
            if groq_ok
            else "Recording saved safely. GROQ_API_KEY is not configured in backend/.env yet — add it and click Retry Transcription."
        )
    else:
        msg = (
            "Recording uploaded and queued for local Faster-Whisper transcription."
            if fw_ok
            else "Recording saved locally. Faster-Whisper is not installed yet — install it and click Retry Transcription."
        )
    return RecordingUploadResponse(
        meeting_id=meeting.id,
        status=meta.get("status", "queued"),
        stage=meta.get("stage", "queued_for_transcription"),
        progress=int(meta.get("progress") or 0),
        duplicate=is_dup,
        client_upload_id=meta.get("client_upload_id"),
        recording_filename=meta.get("recording_filename"),
        recording_size_bytes=int(meta.get("recording_size_bytes") or 0),
        channels=meta.get("channels"),
        sample_rate=meta.get("sample_rate"),
        duration_seconds=meta.get("duration_seconds"),
        stt_provider=meta.get("stt_provider") or provider,
        stt_configured=stt_ok,
        detected_language=meta.get("detected_language"),
        faster_whisper_installed=fw_ok,
        error=meta.get("error"),
        message=msg,
    )


def _build_job_status(db: Session, meeting: Meeting) -> TranscriptionJobStatusResponse:
    meta = whisper_service.read_job_meta(meeting.id)
    chunk_count = (
        db.scalar(select(func.count(TranscriptChunk.id)).where(TranscriptChunk.meeting_id == meeting.id))
        or 0
    )
    provider = meta.get("stt_provider") or meeting.stt_provider or (settings.stt_provider or "groq").strip().lower()
    groq_ok = bool((settings.groq_api_key or "").strip())
    fw_ok = whisper_service.is_faster_whisper_installed()
    return TranscriptionJobStatusResponse(
        meeting_id=meeting.id,
        status=meta.get("status", meeting.transcription_status if meeting.transcription_status != "not_started" else "idle"),
        stage=meta.get("stage", "waiting"),
        progress=int(meta.get("progress") or 0),
        error=meta.get("error"),
        recording_filename=meta.get("recording_filename"),
        recording_size_bytes=int(meta.get("recording_size_bytes") or 0),
        channels=meta.get("channels"),
        sample_rate=meta.get("sample_rate"),
        duration_seconds=meeting.duration_seconds or meta.get("duration_seconds"),
        utterance_count=int(meta.get("utterance_count") or chunk_count),
        source_id=meeting.source_id,
        stt_provider=provider,
        stt_configured=groq_ok if provider == "groq" else fw_ok,
        detected_language=meta.get("detected_language"),
        gemini_status=meta.get("gemini_status"),
        faster_whisper_installed=fw_ok,
        updated_at=meta.get("updated_at"),
    )


@router.post("/extension/meetings/{meeting_id}/upload-recording", response_model=RecordingUploadResponse)
async def extension_upload_recording(
    meeting_id: int,
    file: UploadFile = File(...),
    client_upload_id: Optional[str] = Form(default=None),
    duration_seconds: Optional[float] = Form(default=None),
    run_gemini: bool = Form(default=True),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> RecordingUploadResponse:
    """Receive finalized post-meeting recording from the paired Chrome extension."""
    token_row = _require_ext_token(db, authorization)
    meeting = db.scalar(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.workspace_id == token_row.workspace_id,
        )
    )
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found in workspace.")
    return await _handle_upload_recording(
        db=db,
        meeting=meeting,
        file=file,
        client_upload_id=client_upload_id,
        duration_seconds=duration_seconds,
        run_gemini=run_gemini,
    )


@router.get("/extension/meetings/{meeting_id}/status", response_model=TranscriptionJobStatusResponse)
def extension_meeting_status(
    meeting_id: int,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> TranscriptionJobStatusResponse:
    token_row = _require_ext_token(db, authorization)
    meeting = db.scalar(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.workspace_id == token_row.workspace_id,
        )
    )
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found in workspace.")
    return _build_job_status(db, meeting)


@router.post("/extension/meetings/{meeting_id}/transcription/retry", response_model=TranscriptionJobStatusResponse)
def extension_retry_transcription(
    meeting_id: int,
    run_gemini: bool = Query(default=True),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> TranscriptionJobStatusResponse:
    token_row = _require_ext_token(db, authorization)
    meeting = db.scalar(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.workspace_id == token_row.workspace_id,
        )
    )
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found in workspace.")
    meta = whisper_service.read_job_meta(meeting.id)
    if not meta.get("recording_filename"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No uploaded recording found for this meeting. Upload a recording first.",
        )
    whisper_service.start_transcription_job(meeting.id, run_gemini=run_gemini)
    return _build_job_status(db, meeting)


@router.post("/meetings/{meeting_id}/upload-recording", response_model=RecordingUploadResponse)
async def web_upload_recording(
    meeting_id: int,
    file: UploadFile = File(...),
    client_upload_id: Optional[str] = Form(default=None),
    duration_seconds: Optional[float] = Form(default=None),
    run_gemini: bool = Form(default=True),
    db: Session = Depends(get_db),
) -> RecordingUploadResponse:
    """Allow uploading a local meeting recording directly from the BriefReady web UI."""
    from app.services import workspace_service

    ws = workspace_service.get_current_workspace(db)
    meeting = db.scalar(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.workspace_id == ws.id)
    )
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")
    return await _handle_upload_recording(
        db=db,
        meeting=meeting,
        file=file,
        client_upload_id=client_upload_id,
        duration_seconds=duration_seconds,
        run_gemini=run_gemini,
    )


@router.get("/meetings/{meeting_id}/transcription/status", response_model=TranscriptionJobStatusResponse)
def get_meeting_job_status(
    meeting_id: int,
    db: Session = Depends(get_db),
) -> TranscriptionJobStatusResponse:
    from app.services import workspace_service

    ws = workspace_service.get_current_workspace(db)
    meeting = db.scalar(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.workspace_id == ws.id)
    )
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")
    return _build_job_status(db, meeting)


@router.post("/meetings/{meeting_id}/transcription/retry", response_model=TranscriptionJobStatusResponse)
def retry_meeting_transcription(
    meeting_id: int,
    run_gemini: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> TranscriptionJobStatusResponse:
    from app.services import workspace_service

    ws = workspace_service.get_current_workspace(db)
    meeting = db.scalar(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.workspace_id == ws.id)
    )
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found.")
    meta = whisper_service.read_job_meta(meeting.id)
    if not meta.get("recording_filename"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No uploaded recording found for this meeting.",
        )
    whisper_service.start_transcription_job(meeting.id, run_gemini=run_gemini)
    return _build_job_status(db, meeting)


# --- Meeting Transcript State & Finalize ---


@router.get("/meetings/{meeting_id}/transcript", response_model=MeetingTranscriptStateResponse)
def get_meeting_transcript(
    meeting_id: int,
    db: Session = Depends(get_db),
) -> MeetingTranscriptStateResponse:
    try:
        return live_transcription.get_meeting_transcript_state(db, meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/meetings/{meeting_id}/transcription/stop", response_model=MeetingTranscriptStateResponse)
async def stop_meeting_transcription(
    meeting_id: int,
    run_gemini: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> MeetingTranscriptStateResponse:
    """Finalize any saved transcript chunks into a Source and optionally trigger Gemini extraction."""
    live_transcription.live_hub.request_stop(meeting_id)
    if live_transcription.live_hub.is_extension_active(meeting_id):
        await asyncio.sleep(0.25)

    try:
        _, _, analysis = live_transcription.finalize_meeting_transcript(
            db, meeting_id, run_gemini=run_gemini
        )
        state = live_transcription.get_meeting_transcript_state(db, meeting_id)
        state.analysis = analysis
        return state
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
