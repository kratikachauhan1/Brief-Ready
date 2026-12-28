from __future__ import annotations

import hashlib
import json
import logging
import mimetypes
import shutil
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.db.session import SessionLocal
from app.models.communication import AudioRecording, CommunicationChangeAlert
from app.models.project import Project
from app.models.source import Source
from app.models.transcript_suggestion import TranscriptSuggestion
from app.schemas.communication import (
    AudioRecordingDetail,
    AudioRecordingSummary,
    AudioSegmentItem,
)
from app.schemas.transcript import TranscriptSuggestionResponse
from app.services import (
    groq_transcription,
    whisper_bootstrap,
    whisper_service,
    workspace_service,
)

logger = logging.getLogger(__name__)

ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".webm", ".ogg", ".flac", ".aac", ".mp4"}
AUDIO_CONTENT_TYPES: Dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".aac": "audio/aac",
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
}

_audio_lock = threading.RLock()
_active_audio_threads: Dict[int, threading.Thread] = {}


def _audio_storage_dir() -> Path:
    d = settings.recordings_dir / "library"
    d.mkdir(parents=True, exist_ok=True)
    return d


def resolve_audio_path(stored_filename: str) -> Path:
    """Resolve stored audio filename safely inside recordings/library (prevents path traversal)."""
    base = _audio_storage_dir().resolve()
    safe_name = Path(stored_filename).name
    target = (base / safe_name).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Invalid audio storage path.")
    return target


def _validate_audio_magic_bytes(ext: str, header: bytes) -> bool:
    """Lightweight binary signature validation to reject spoofed non-audio files."""
    if len(header) < 12:
        return False
    # Reject obvious text/HTML/scripts renamed as audio
    stripped = header.lstrip().lower()
    if stripped.startswith((b"<!doctype", b"<html", b"<script", b"<?php", b"#!/")):
        return False
    if ext == ".wav":
        return header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    if ext == ".mp3":
        # ID3 tag or MPEG frame sync (0xFF 0xEx / 0xFx)
        return header[:3] == b"ID3" or (header[0] == 0xFF and (header[1] & 0xE0) == 0xE0)
    if ext == ".flac":
        return header[:4] == b"fLaC"
    if ext == ".ogg":
        return header[:4] == b"OggS"
    if ext == ".webm":
        return header[:4] == b"\x1a\x45\xdf\xa3"
    if ext in {".m4a", ".mp4"}:
        return header[4:8] == b"ftyp"
    if ext == ".aac":
        return header[0] == 0xFF and (header[1] & 0xF0) == 0xF0
    return True


def _format_ms(ms: int) -> str:
    total_sec = max(0, int(ms // 1000))
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def _parse_json_list(raw: Optional[str]) -> list:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def _to_summary(
    rec: AudioRecording,
    project_name: Optional[str],
    counts: dict[str, int],
    *,
    duplicate: bool = False,
) -> AudioRecordingSummary:
    return AudioRecordingSummary(
        id=rec.id,
        workspace_id=rec.workspace_id,
        project_id=rec.project_id,
        project_name=project_name,
        client_id=rec.client_id,
        meeting_id=rec.meeting_id,
        source_id=rec.source_id,
        title=rec.title,
        description=rec.description,
        original_filename=rec.original_filename,
        file_format=rec.file_format,
        content_type=rec.content_type,
        file_size_bytes=rec.file_size_bytes,
        channels=rec.channels,
        sample_rate=rec.sample_rate,
        duration_seconds=rec.duration_seconds,
        status=rec.status,
        stage=rec.stage,
        progress=rec.progress,
        error_message=rec.error_message,
        retry_count=rec.retry_count,
        stt_provider=rec.stt_provider,
        utterance_count=rec.utterance_count,
        speakers=[str(s) for s in _parse_json_list(rec.speakers_json)],
        gemini_status=rec.gemini_status,
        pending_count=counts.get("pending", 0),
        approved_count=counts.get("approved", 0),
        dismissed_count=counts.get("dismissed", 0),
        duplicate=duplicate,
        audio_stream_url=f"/api/audio/{rec.id}/stream",
        audio_download_url=f"/api/audio/{rec.id}/download",
        processed_at=rec.processed_at,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
    )


def _get_suggestion_counts_by_source(db: Session, source_ids: List[int]) -> Dict[int, Dict[str, int]]:
    if not source_ids:
        return {}
    rows = db.execute(
        select(
            TranscriptSuggestion.source_id,
            TranscriptSuggestion.approval_status,
            func.count(TranscriptSuggestion.id),
        )
        .where(TranscriptSuggestion.source_id.in_(source_ids))
        .group_by(TranscriptSuggestion.source_id, TranscriptSuggestion.approval_status)
    ).all()
    counts: Dict[int, Dict[str, int]] = {}
    for sid, st, cnt in rows:
        counts.setdefault(sid, {})[st] = cnt
    return counts


def _get_recording_in_workspace(db: Session, recording_id: int, workspace_id: int) -> AudioRecording:
    rec = db.scalar(
        select(AudioRecording).where(
            AudioRecording.id == recording_id,
            AudioRecording.workspace_id == workspace_id,
        )
    )
    if not rec:
        raise ValueError(f"Audio recording {recording_id} not found.")
    return rec


def create_audio_recording(
    db: Session,
    *,
    project_id: int,
    filename: str,
    content_bytes: bytes,
    title: Optional[str] = None,
    description: Optional[str] = None,
    meeting_id: Optional[int] = None,
    auto_process: bool = True,
    run_gemini: bool = True,
) -> Tuple[AudioRecordingDetail, bool]:
    """Validate, securely store, persist, and optionally queue transcription for an uploaded audio file."""
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    safe_orig_name = Path(filename or "recording.wav").name
    ext = Path(safe_orig_name).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(
            f"Unsupported audio format '{ext or 'unknown'}'. "
            f"Allowed formats: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}."
        )

    if not content_bytes or len(content_bytes) < 32:
        raise ValueError("Uploaded audio file is empty or corrupted.")

    max_bytes = settings.max_recording_upload_mb * 1024 * 1024
    if len(content_bytes) > max_bytes:
        raise ValueError(
            f"Audio file exceeds the {settings.max_recording_upload_mb} MB upload limit."
        )

    if not _validate_audio_magic_bytes(ext, content_bytes[:32]):
        raise ValueError(
            f"File content does not match a valid {ext.upper().lstrip('.')} audio file."
        )

    content_hash = hashlib.sha256(content_bytes).hexdigest()
    dup = db.scalar(
        select(AudioRecording).where(
            AudioRecording.project_id == project.id,
            AudioRecording.workspace_id == ws.id,
            AudioRecording.content_hash == content_hash,
        )
    )
    if dup is not None:
        return get_audio_recording_detail(db, dup.id, duplicate=True), True

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = resolve_audio_path(stored_name)
    dest.write_bytes(content_bytes)

    channels, sample_rate, duration = None, None, None
    if ext == ".wav":
        channels, sample_rate, _sw, duration = whisper_service.inspect_wav_header(dest)

    guessed_ct = AUDIO_CONTENT_TYPES.get(ext) or mimetypes.guess_type(safe_orig_name)[0] or "application/octet-stream"
    clean_title = (title or "").strip() or Path(safe_orig_name).stem.replace("_", " ").replace("-", " ").strip() or "Uploaded Recording"

    rec = AudioRecording(
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        meeting_id=meeting_id,
        title=clean_title[:250],
        description=(description or "").strip() or None,
        original_filename=safe_orig_name[:255],
        stored_filename=stored_name,
        file_format=ext.lstrip("."),
        content_type=guessed_ct,
        file_size_bytes=len(content_bytes),
        content_hash=content_hash,
        channels=channels,
        sample_rate=sample_rate,
        duration_seconds=round(duration, 2) if duration is not None else None,
        status="queued" if auto_process else "uploaded",
        stage="queued_for_transcription" if auto_process else "awaiting_transcription",
        progress=5 if auto_process else 0,
        stt_provider=(settings.stt_provider or "groq").strip().lower(),
    )
    db.add(rec)
    db.flush()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="audio_recording",
        entity_id=rec.id,
        action="uploaded",
        summary=f"Uploaded audio recording '{rec.title}' ({rec.file_format.upper()}, {len(content_bytes) // 1024} KB).",
    )
    db.commit()
    db.refresh(rec)

    if auto_process:
        start_audio_processing_job(rec.id, run_gemini=run_gemini)

    return get_audio_recording_detail(db, rec.id), False


def list_audio_recordings(
    db: Session,
    project_id: Optional[int] = None,
) -> List[AudioRecordingSummary]:
    ws = workspace_service.get_current_workspace(db)
    stmt = (
        select(AudioRecording, Project.name)
        .join(Project, AudioRecording.project_id == Project.id)
        .where(AudioRecording.workspace_id == ws.id)
        .order_by(AudioRecording.created_at.desc(), AudioRecording.id.desc())
    )
    if project_id is not None:
        stmt = stmt.where(AudioRecording.project_id == project_id)
    rows = db.execute(stmt).all()
    if not rows:
        return []
    sids = [r[0].source_id for r in rows if r[0].source_id is not None]
    counts_map = _get_suggestion_counts_by_source(db, sids)
    return [
        _to_summary(rec, pname, counts_map.get(rec.source_id or -1, {}))
        for rec, pname in rows
    ]


def get_audio_recording_detail(
    db: Session,
    recording_id: int,
    *,
    duplicate: bool = False,
) -> AudioRecordingDetail:
    ws = workspace_service.get_current_workspace(db)
    rec = _get_recording_in_workspace(db, recording_id, ws.id)
    project = db.get(Project, rec.project_id)
    suggestions: List[TranscriptSuggestionResponse] = []
    counts: Dict[str, int] = {}
    alert_count = 0
    if rec.source_id is not None:
        sug_rows = list(
            db.scalars(
                select(TranscriptSuggestion)
                .where(TranscriptSuggestion.source_id == rec.source_id)
                .order_by(TranscriptSuggestion.id.asc())
            ).all()
        )
        for s in sug_rows:
            counts[s.approval_status] = counts.get(s.approval_status, 0) + 1
        suggestions = [TranscriptSuggestionResponse.model_validate(s) for s in sug_rows]
        alert_count = (
            db.scalar(
                select(func.count(CommunicationChangeAlert.id)).where(
                    CommunicationChangeAlert.new_source_id == rec.source_id
                )
            )
            or 0
        )

    summary = _to_summary(rec, project.name if project else None, counts, duplicate=duplicate)
    raw_segments = _parse_json_list(rec.transcript_segments_json)
    segments = [AudioSegmentItem.model_validate(seg) for seg in raw_segments]
    return AudioRecordingDetail(
        **summary.model_dump(),
        transcript_text=rec.transcript_text,
        segments=segments,
        suggestions=suggestions,
        alert_count=alert_count,
    )


def delete_audio_recording(db: Session, recording_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    rec = _get_recording_in_workspace(db, recording_id, ws.id)
    title = rec.title
    pid = rec.project_id
    cid = rec.client_id
    try:
        audio_path = resolve_audio_path(rec.stored_filename)
        if audio_path.exists():
            audio_path.unlink()
    except Exception as exc:
        logger.warning("Could not remove audio file for recording %s: %s", recording_id, exc)
    db.delete(rec)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=pid,
        client_id=cid,
        entity_type="audio_recording",
        entity_id=recording_id,
        action="deleted",
        summary=f"Deleted audio recording '{title}'.",
    )
    db.commit()


def _update_progress(recording_id: int, **fields) -> None:
    db = SessionLocal()
    try:
        rec = db.get(AudioRecording, recording_id)
        if not rec:
            return
        for k, v in fields.items():
            setattr(rec, k, v)
        rec.updated_at = utc_now()
        db.commit()
    finally:
        db.close()


def _transcribe_with_faster_whisper(
    rec_path: Path,
    recording_id: int,
    channels: Optional[int],
    duration: Optional[float],
) -> List[dict]:
    """Reuse BriefReady's pinned local Faster-Whisper model and stereo WAV splitting."""
    model_path = whisper_bootstrap.ensure_model_ready(verify_load=False)
    device, compute_type = whisper_bootstrap.detect_compute_device(settings.whisper_device)
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]

    model = WhisperModel(str(model_path), device=device, compute_type=compute_type)
    temp_dir: Optional[Path] = None
    try:
        targets: List[Tuple[int, str, Path]] = []
        if rec_path.suffix.lower() == ".wav":
            ch, _sr, sampwidth, _dur = whisper_service.inspect_wav_header(rec_path)
            if ch == 2 and sampwidth == 2:
                temp_dir = Path(tempfile.mkdtemp(prefix=f"br_audio_{recording_id}_"))
                ch0, ch1 = whisper_service.split_stereo_wav_to_mono(rec_path, temp_dir)
                if whisper_service._has_audio_energy(ch0):
                    targets.append((0, "Client", ch0))
                if whisper_service._has_audio_energy(ch1):
                    targets.append((1, "You (Freelancer)", ch1))
            else:
                targets.append((0, "Speaker", rec_path))
        else:
            targets.append((0, "Speaker", rec_path))

        utterances: List[dict] = []
        total_targets = max(1, len(targets))
        for idx, (ch_num, speaker, audio_path) in enumerate(targets):
            base_pct = 20 + int((idx / total_targets) * 58)
            span_pct = int(58 / total_targets)
            _update_progress(
                recording_id,
                status="processing",
                progress=base_pct,
                stage=f"transcribing_{'client_channel' if ch_num == 0 and len(targets) == 2 else 'audio'}",
            )
            kwargs = {"vad_filter": True}
            if settings.whisper_language:
                kwargs["language"] = settings.whisper_language

            audio_input, known_dur = whisper_service.decode_audio_to_float32(audio_path, sampling_rate=16000)

            segments, info = model.transcribe(audio_input, **kwargs)
            seg_dur = max(1.0, float(getattr(info, "duration", 0.0) or known_dur or duration or 1.0))
            for seg in segments:
                text = (seg.text or "").strip()
                if not text:
                    continue
                start_ms = int(float(seg.start) * 1000)
                end_ms = max(start_ms + 200, int(float(seg.end) * 1000))
                utterances.append(
                    {
                        "channel": ch_num,
                        "speaker": speaker,
                        "text": text,
                        "start_ms": start_ms,
                        "end_ms": end_ms,
                        "timestamp_label": _format_ms(start_ms),
                    }
                )
                frac = min(1.0, float(seg.end) / seg_dur)
                _update_progress(
                    recording_id,
                    progress=min(78, base_pct + int(frac * span_pct)),
                    utterance_count=len(utterances),
                )

        utterances.sort(key=lambda u: (u["start_ms"], u["channel"]))
        for i, u in enumerate(utterances, start=1):
            u["seq"] = i
        return utterances
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


def _run_audio_worker(recording_id: int, run_gemini: bool = True) -> None:
    from app.services import intelligence_service

    db = SessionLocal()
    try:
        rec = db.get(AudioRecording, recording_id)
        if not rec:
            return
        rec_path = resolve_audio_path(rec.stored_filename)
        if not rec_path.exists():
            rec.status = "failed"
            rec.stage = "file_missing"
            rec.progress = 0
            rec.error_message = "Original audio file could not be found on disk."
            rec.updated_at = utc_now()
            db.commit()
            return

        provider = (settings.stt_provider or "groq").strip().lower()
        if provider == "groq":
            if not groq_transcription.is_groq_configured():
                rec.status = "failed"
                rec.stage = "missing_api_key"
                rec.progress = 0
                rec.stt_provider = "groq"
                rec.error_message = (
                    "GROQ_API_KEY is not configured in backend/.env. "
                    "Add your Groq API key to backend/.env and click Retry — your recording is safely saved."
                )
                rec.updated_at = utc_now()
                db.commit()
                return

            rec.status = "processing"
            rec.stage = "transcribing_groq"
            rec.progress = 12
            rec.stt_provider = "groq"
            rec.error_message = None
            rec.updated_at = utc_now()
            db.commit()
            db.close()
            db = None

            def _on_groq_progress(stage: str, pct: int, count: int) -> None:
                _update_progress(
                    recording_id,
                    status="processing",
                    stage=stage,
                    progress=pct,
                    utterance_count=count,
                )

            groq_result = groq_transcription.transcribe_audio_file(
                rec_path,
                context_label=f"audio:{recording_id}",
                progress_cb=_on_groq_progress,
                split_stereo=True,
            )
            utterances = groq_result.utterances
            used_provider_label = f"Groq Whisper ({groq_result.model})"
            used_provider_key = "groq"
            detected_language = groq_result.detected_language
        else:
            if not settings.local_whisper_enabled or not whisper_service.is_faster_whisper_installed():
                rec.status = "failed"
                rec.stage = "whisper_unavailable"
                rec.progress = 0
                rec.stt_provider = "faster-whisper"
                rec.error_message = (
                    "Local Faster-Whisper is unavailable in this environment. "
                    "Install faster-whisper (or switch STT_PROVIDER=groq) and click Retry."
                )
                rec.updated_at = utc_now()
                db.commit()
                return

            rec.status = "processing"
            rec.stage = "loading_whisper_model"
            rec.progress = 12
            rec.stt_provider = "faster-whisper"
            rec.error_message = None
            rec.updated_at = utc_now()
            db.commit()
            channels = rec.channels
            duration = rec.duration_seconds
            db.close()
            db = None

            utterances = _transcribe_with_faster_whisper(rec_path, recording_id, channels, duration)
            used_provider_label = "Faster-Whisper"
            used_provider_key = "faster-whisper"
            detected_language = None

        db = SessionLocal()
        rec = db.get(AudioRecording, recording_id)
        if not rec:
            return

        if not utterances:
            rec.status = "completed"
            rec.stage = "completed_no_speech"
            rec.progress = 100
            rec.stt_provider = used_provider_key
            rec.utterance_count = 0
            rec.transcript_text = ""
            rec.transcript_segments_json = "[]"
            rec.gemini_status = "skipped"
            rec.processed_at = utc_now()
            rec.updated_at = utc_now()
            db.commit()
            return

        rec.stage = "saving_transcript"
        rec.progress = 82
        rec.stt_provider = used_provider_key
        lines = [f"[{u['timestamp_label']}] {u['speaker']}: {u['text']}" for u in utterances]
        speakers = list(dict.fromkeys(u["speaker"] for u in utterances))
        full_text = "\n".join(lines)
        t_hash = hashlib.sha256(full_text.encode("utf-8")).hexdigest()

        source = db.get(Source, rec.source_id) if rec.source_id else None
        if source:
            source.raw_content = full_text
            source.original_content = full_text
            source.participants = ", ".join(speakers)[:500]
            source.speakers_json = json.dumps(speakers)
            source.content_hash = t_hash
        else:
            source = Source(
                project_id=rec.project_id,
                client_id=rec.client_id,
                title=f"{rec.title} (Audio Recording)"[:200],
                source_type="audio_recording",
                participants=", ".join(speakers)[:500],
                raw_content=full_text,
                original_content=full_text,
                external_ref=f"audio:{rec.id}:{rec.content_hash[:16]}"[:500],
                file_name=rec.original_filename[:255],
                file_format=rec.file_format[:20],
                content_hash=t_hash,
                speakers_json=json.dumps(speakers),
            )
            db.add(source)
            db.flush()
            rec.source_id = source.id

        rec.transcript_text = full_text
        rec.transcript_segments_json = json.dumps(utterances)
        rec.speakers_json = json.dumps(speakers)
        rec.utterance_count = len(utterances)
        rec.updated_at = utc_now()
        lang_suffix = f", language: {detected_language}" if detected_language else ""
        workspace_service.log_activity(
            db,
            workspace_id=rec.workspace_id,
            project_id=rec.project_id,
            client_id=rec.client_id,
            entity_type="audio_recording",
            entity_id=rec.id,
            action="transcribed",
            summary=(
                f"Transcribed audio '{rec.title}' ({len(utterances)} segment(s){lang_suffix}) "
                f"with {used_provider_label}."
            ),
        )
        db.commit()

        gemini_status = "skipped"
        if run_gemini:
            rec.stage = "extracting_intelligence"
            rec.progress = 90
            db.commit()
            try:
                analysis = intelligence_service.extract_intelligence_for_source(
                    db, source.id, mode="audio_recording"
                )
                gemini_status = analysis.status
            except Exception as exc:
                logger.warning("Audio intelligence extraction failed for %s: %s", recording_id, exc)
                gemini_status = "failed"

            rec.stage = "detecting_scope_changes"
            rec.progress = 96
            db.commit()
            try:
                intelligence_service.detect_changes_for_project(
                    db, rec.project_id, focus_source_id=source.id
                )
            except Exception as exc:
                logger.warning("Scope change detection failed for audio %s: %s", recording_id, exc)

        rec.status = "completed"
        rec.stage = "completed"
        rec.progress = 100
        rec.gemini_status = gemini_status
        rec.error_message = None
        rec.processed_at = utc_now()
        rec.updated_at = utc_now()
        db.commit()
    except Exception as exc:
        logger.warning("Audio processing failed for recording %s: %s", recording_id, type(exc).__name__)
        if db is None:
            db = SessionLocal()
        try:
            rec = db.get(AudioRecording, recording_id)
            if rec:
                rec.status = "failed"
                rec.stage = "missing_api_key" if isinstance(exc, groq_transcription.GroqConfigError) else "failed"
                rec.progress = 0
                rec.error_message = (
                    str(exc)
                    if isinstance(exc, groq_transcription.GroqTranscriptionError)
                    else f"Transcription error: {exc}"
                )
                rec.updated_at = utc_now()
                db.commit()
        except Exception:
            pass
    finally:
        if db is not None:
            db.close()
        with _audio_lock:
            _active_audio_threads.pop(recording_id, None)


def start_audio_processing_job(recording_id: int, *, run_gemini: bool = True) -> None:
    """Launch background Faster-Whisper transcription & AI extraction for an AudioRecording."""
    with _audio_lock:
        existing = _active_audio_threads.get(recording_id)
        if existing and existing.is_alive():
            return
        t = threading.Thread(
            target=_run_audio_worker,
            args=(recording_id, run_gemini),
            name=f"audio-recording-{recording_id}",
            daemon=True,
        )
        _active_audio_threads[recording_id] = t
        t.start()


def retry_audio_recording(
    db: Session,
    recording_id: int,
    *,
    run_gemini: bool = True,
) -> AudioRecordingDetail:
    ws = workspace_service.get_current_workspace(db)
    rec = _get_recording_in_workspace(db, recording_id, ws.id)
    rec.status = "queued"
    rec.stage = "queued_for_transcription"
    rec.progress = 5
    rec.error_message = None
    rec.retry_count = (rec.retry_count or 0) + 1
    rec.updated_at = utc_now()
    db.commit()
    start_audio_processing_job(rec.id, run_gemini=run_gemini)
    return get_audio_recording_detail(db, rec.id)
