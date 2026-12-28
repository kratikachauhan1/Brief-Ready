from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
from datetime import timedelta, timezone
from typing import Dict, List, Optional, Set

from fastapi import WebSocket
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.models.live import ExtensionPairingCode, ExtensionToken, TranscriptChunk
from app.models.meeting import Meeting
from app.models.source import Source
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.live import MeetingTranscriptStateResponse, TranscriptChunkResponse
from app.services import transcript_service, workspace_service


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def format_ms_timestamp(ms: int) -> str:
    total_sec = max(0, int(ms // 1000))
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


# --- Extension Pairing & Token Auth ---


def create_pairing_code(db: Session) -> ExtensionPairingCode:
    user, ws = workspace_service.ensure_default_user_and_workspace(db)
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    code = "".join(secrets.choice(alphabet) for _ in range(6))
    rec = ExtensionPairingCode(
        workspace_id=ws.id,
        user_id=user.id,
        code=code,
        expires_at=utc_now() + timedelta(minutes=10),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def exchange_pairing_code(db: Session, code: str, label: str) -> tuple[str, ExtensionToken]:
    clean = code.strip().upper()
    rec = db.scalar(
        select(ExtensionPairingCode).where(ExtensionPairingCode.code == clean)
    )
    if not rec:
        raise ValueError("Invalid pairing code.")
    if rec.used_at is not None:
        raise ValueError("Pairing code has already been used.")
    exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
    if exp < utc_now():
        raise ValueError("Pairing code has expired. Generate a new code in BriefReady.")

    raw_token = f"br_ext_{secrets.token_urlsafe(32)}"
    token_row = ExtensionToken(
        workspace_id=rec.workspace_id,
        user_id=rec.user_id,
        label=label.strip()[:120] or "Chrome Extension",
        token_hash=_hash_token(raw_token),
    )
    rec.used_at = utc_now()
    db.add(token_row)
    db.commit()
    db.refresh(token_row)
    return raw_token, token_row


def verify_extension_token(db: Session, raw_token: Optional[str]) -> Optional[ExtensionToken]:
    if not raw_token:
        return None
    token_hash = _hash_token(raw_token.strip())
    row = db.scalar(
        select(ExtensionToken).where(
            ExtensionToken.token_hash == token_hash,
            ExtensionToken.revoked_at.is_(None),
        )
    )
    if not row:
        return None
    row.last_used_at = utc_now()
    db.commit()
    return row


def list_extension_devices(db: Session) -> List[ExtensionToken]:
    ws = workspace_service.get_current_workspace(db)
    return list(
        db.scalars(
            select(ExtensionToken)
            .where(ExtensionToken.workspace_id == ws.id)
            .order_by(ExtensionToken.created_at.desc())
        ).all()
    )


def revoke_extension_device(db: Session, device_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    row = db.scalar(
        select(ExtensionToken).where(
            ExtensionToken.id == device_id,
            ExtensionToken.workspace_id == ws.id,
        )
    )
    if not row:
        raise ValueError(f"Device {device_id} not found.")
    row.revoked_at = utc_now()
    db.commit()


# --- In-Memory Live Broadcast Hub ---


class MeetingLiveHub:
    """Broadcasts live transcript events to connected BriefReady UI WebSockets."""

    def __init__(self) -> None:
        self._subscribers: Dict[int, Set[WebSocket]] = {}
        self._active_extensions: Set[int] = set()
        self._stop_signals: Dict[int, asyncio.Event] = {}

    def register_ui(self, meeting_id: int, ws: WebSocket) -> None:
        self._subscribers.setdefault(meeting_id, set()).add(ws)

    def unregister_ui(self, meeting_id: int, ws: WebSocket) -> None:
        group = self._subscribers.get(meeting_id)
        if group:
            group.discard(ws)
            if not group:
                self._subscribers.pop(meeting_id, None)

    def set_extension_active(self, meeting_id: int, active: bool) -> asyncio.Event:
        if active:
            self._active_extensions.add(meeting_id)
            ev = asyncio.Event()
            self._stop_signals[meeting_id] = ev
            return ev
        self._active_extensions.discard(meeting_id)
        return self._stop_signals.pop(meeting_id, asyncio.Event())

    def is_extension_active(self, meeting_id: int) -> bool:
        return meeting_id in self._active_extensions

    def request_stop(self, meeting_id: int) -> None:
        ev = self._stop_signals.get(meeting_id)
        if ev:
            ev.set()

    async def broadcast(self, meeting_id: int, event: dict) -> None:
        group = list(self._subscribers.get(meeting_id) or ())
        if not group:
            return
        payload = json.dumps(event)
        stale: List[WebSocket] = []
        for ws in group:
            try:
                await ws.send_text(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.unregister_ui(meeting_id, ws)


live_hub = MeetingLiveHub()


# --- Chunk Persistence & Finalization ---


def get_next_seq(db: Session, meeting_id: int) -> int:
    max_seq = db.scalar(
        select(func.max(TranscriptChunk.seq)).where(TranscriptChunk.meeting_id == meeting_id)
    )
    return 1 if max_seq is None else int(max_seq) + 1


def get_elapsed_offset_ms(db: Session, meeting_id: int) -> int:
    max_end = db.scalar(
        select(func.max(TranscriptChunk.end_ms)).where(TranscriptChunk.meeting_id == meeting_id)
    )
    return 0 if max_end is None else int(max_end)


def persist_final_chunk(
    db: Session,
    *,
    meeting: Meeting,
    seq: int,
    channel: int,
    speaker: str,
    text: str,
    start_ms: int,
    end_ms: int,
    confidence: Optional[float],
    provider: str,
) -> TranscriptChunk:
    existing = db.scalar(
        select(TranscriptChunk).where(
            TranscriptChunk.meeting_id == meeting.id,
            TranscriptChunk.seq == seq,
        )
    )
    if existing:
        return existing

    row = TranscriptChunk(
        workspace_id=meeting.workspace_id,
        meeting_id=meeting.id,
        seq=seq,
        channel=channel,
        speaker=speaker[:120],
        text=text.strip(),
        start_ms=max(0, int(start_ms)),
        end_ms=max(0, int(end_ms)),
        is_final=True,
        confidence=confidence,
        provider=provider,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_meeting_transcript_state(db: Session, meeting_id: int) -> MeetingTranscriptStateResponse:
    from app.services import whisper_service

    ws = workspace_service.get_current_workspace(db)
    meeting = db.scalar(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.workspace_id == ws.id)
    )
    if not meeting:
        raise ValueError(f"Meeting {meeting_id} not found.")

    chunks = list(
        db.scalars(
            select(TranscriptChunk)
            .where(TranscriptChunk.meeting_id == meeting.id)
            .order_by(TranscriptChunk.seq.asc())
        ).all()
    )
    job = whisper_service.read_job_meta(meeting.id)
    return MeetingTranscriptStateResponse(
        meeting_id=meeting.id,
        transcription_status=meeting.transcription_status,
        meeting_status=meeting.status,
        stt_provider=meeting.stt_provider or settings.stt_provider,
        duration_seconds=meeting.duration_seconds or job.get("duration_seconds"),
        estimated_cost_usd=0.0,
        started_at=meeting.started_at,
        ended_at=meeting.ended_at,
        source_id=meeting.source_id,
        chunks=[TranscriptChunkResponse.model_validate(c) for c in chunks],
        extension_connected=live_hub.is_extension_active(meeting.id),
        max_minutes_per_meeting=settings.stt_max_minutes_per_meeting,
        estimated_usd_per_minute=0.0,
        faster_whisper_installed=whisper_service.is_faster_whisper_installed(),
        detected_language=job.get("detected_language"),
        job_status=job.get("status", "idle"),
        job_stage=job.get("stage", "waiting"),
        job_progress=int(job.get("progress") or 0),
        job_error=job.get("error"),
        recording_filename=job.get("recording_filename"),
        recording_size_bytes=int(job.get("recording_size_bytes") or 0),
        gemini_status=job.get("gemini_status"),
    )


def finalize_meeting_transcript(
    db: Session,
    meeting_id: int,
    *,
    run_gemini: bool = True,
) -> tuple[Meeting, Optional[Source], Optional[AnalysisResultSummary]]:
    """Assemble final transcript chunks into a Source and trigger Gemini extraction."""
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise ValueError(f"Meeting {meeting_id} not found.")

    chunks = list(
        db.scalars(
            select(TranscriptChunk)
            .where(TranscriptChunk.meeting_id == meeting.id)
            .order_by(TranscriptChunk.seq.asc())
        ).all()
    )

    now = utc_now()
    meeting.ended_at = now
    if meeting.started_at:
        st = meeting.started_at if meeting.started_at.tzinfo else meeting.started_at.replace(tzinfo=timezone.utc)
        elapsed_sec = max(1, int((now - st).total_seconds()))
        meeting.duration_seconds = max(meeting.duration_seconds or 0, elapsed_sec)
    elif chunks:
        meeting.duration_seconds = max(1, int(max(c.end_ms for c in chunks) // 1000))

    if meeting.duration_seconds:
        meeting.estimated_cost_usd = 0.0

    if not chunks:
        meeting.transcription_status = "completed"
        meeting.status = "completed"
        meeting.updated_at = now
        db.commit()
        return meeting, None, None

    lines: List[str] = []
    speakers_seen: List[str] = []
    for c in chunks:
        ts = format_ms_timestamp(c.start_ms)
        lines.append(f"[{ts}] {c.speaker}: {c.text}")
        if c.speaker not in speakers_seen:
            speakers_seen.append(c.speaker)

    full_text = "\n".join(lines)
    content_hash = hashlib.sha256(full_text.encode("utf-8")).hexdigest()

    if meeting.source_id:
        source = db.get(Source, meeting.source_id)
        if source:
            source.raw_content = full_text
            source.original_content = full_text
            source.participants = ", ".join(speakers_seen)
            source.speakers_json = json.dumps(speakers_seen)
            source.content_hash = content_hash
        else:
            source = None
    else:
        source = None

    if source is None:
        source = Source(
            project_id=meeting.project_id,
            client_id=meeting.client_id,
            title=f"{meeting.title} (Live Transcript)"[:200],
            source_type="manual_transcript",
            participants=", ".join(speakers_seen)[:500],
            raw_content=full_text,
            original_content=full_text,
            external_ref=f"live-meeting:{meeting.id}",
            meeting_title=meeting.title[:250],
            meeting_date=meeting.start_time.date() if meeting.start_time else None,
            meeting_ref=meeting.calendar_event_id or meeting.meeting_code or f"meeting-{meeting.id}",
            file_format="live",
            content_hash=content_hash,
            speakers_json=json.dumps(speakers_seen),
        )
        db.add(source)
        db.flush()
        meeting.source_id = source.id

    meeting.transcription_status = "processing" if run_gemini else "completed"
    meeting.status = "completed"
    meeting.updated_at = now
    workspace_service.log_activity(
        db,
        workspace_id=meeting.workspace_id,
        project_id=meeting.project_id,
        client_id=meeting.client_id,
        entity_type="meeting",
        entity_id=meeting.id,
        action="transcript_finalized",
        summary=(
            f"Finalized live transcript for '{meeting.title}' "
            f"({len(chunks)} utterances, est. ${meeting.estimated_cost_usd or 0:.4f})."
        ),
    )
    db.commit()
    db.refresh(source)

    analysis: Optional[AnalysisResultSummary] = None
    if run_gemini:
        analysis = transcript_service.extract_suggestions_for_source(db, source.id)
        meeting.transcription_status = "completed"
        meeting.updated_at = utc_now()
        db.commit()

    return meeting, source, analysis
