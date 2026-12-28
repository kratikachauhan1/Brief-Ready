"""Meeting audio storage, validation, stereo splitting, and Groq transcription jobs.

Used by Google Meet Chrome extension uploads and direct web UI meeting uploads.
All speech-to-text transcription runs strictly through the backend Groq API
integration (`groq_transcription.py`) — zero local models or Deepgram fallbacks.
"""

from __future__ import annotations

import hashlib
import json
import logging
import struct
import threading
import wave
from pathlib import Path
from typing import Dict, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.db.session import SessionLocal
from app.models.live import TranscriptChunk
from app.models.meeting import Meeting
from app.models.source import Source
from app.services import groq_transcription, transcript_service, workspace_service

logger = logging.getLogger(__name__)

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac", ".aac", ".mp4"}
_job_lock = threading.RLock()
_active_threads: Dict[int, threading.Thread] = {}


def validate_audio_magic_bytes(ext: str, header: bytes) -> bool:
    """Lightweight binary signature validation to reject spoofed non-audio files."""
    if len(header) < 12:
        return False
    stripped = header.lstrip().lower()
    if stripped.startswith((b"<!doctype", b"<html", b"<script", b"<?php", b"#!/")):
        return False
    if ext == ".wav":
        return header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    if ext == ".mp3":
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


def _meeting_dir(meeting_id: int) -> Path:
    d = settings.recordings_dir / f"meeting_{meeting_id}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _job_meta_path(meeting_id: int) -> Path:
    return _meeting_dir(meeting_id) / "job.json"


def read_job_meta(meeting_id: int) -> dict:
    p = settings.recordings_dir / f"meeting_{meeting_id}" / "job.json"
    if not p.exists():
        return {
            "status": "idle",
            "progress": 0,
            "stage": "waiting",
            "error": None,
            "client_upload_id": None,
            "content_hash": None,
            "recording_filename": None,
            "recording_size_bytes": 0,
            "channels": None,
            "sample_rate": None,
            "duration_seconds": None,
            "utterance_count": 0,
            "stt_provider": "groq",
            "detected_language": None,
            "gemini_status": None,
            "updated_at": None,
        }
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"status": "idle", "progress": 0, "stage": "waiting", "error": None}


def write_job_meta(meeting_id: int, updates: dict) -> dict:
    with _job_lock:
        current = read_job_meta(meeting_id)
        current.update(updates)
        current["updated_at"] = utc_now().isoformat()
        _job_meta_path(meeting_id).write_text(json.dumps(current, indent=2), encoding="utf-8")
        return current


def inspect_wav_header(path: Path) -> Tuple[Optional[int], Optional[int], Optional[int], Optional[float]]:
    """Return (channels, sample_rate, sampwidth, duration_seconds) for valid WAV files."""
    try:
        with wave.open(str(path), "rb") as wf:
            channels = wf.getnchannels()
            sample_rate = wf.getframerate()
            sampwidth = wf.getsampwidth()
            frames = wf.getnframes()
            duration = (frames / float(sample_rate)) if sample_rate > 0 else 0.0
            return channels, sample_rate, sampwidth, duration
    except Exception:
        return None, None, None, None


def split_stereo_wav_to_mono(src_path: Path, out_dir: Path) -> Tuple[Path, Path]:
    """Split a 16-bit stereo WAV (Ch 0 = Meet tab/Client, Ch 1 = Mic/You) into two mono WAVs.

    Uses Python stdlib only so channel separation works identically on Windows and Linux.
    """
    ch0_path = out_dir / "channel_0_client.wav"
    ch1_path = out_dir / "channel_1_you.wav"
    with wave.open(str(src_path), "rb") as src:
        channels = src.getnchannels()
        sampwidth = src.getsampwidth()
        framerate = src.getframerate()
        if channels != 2 or sampwidth != 2:
            raise ValueError(
                f"Expected 16-bit 2-channel stereo WAV, got channels={channels}, sampwidth={sampwidth}."
            )
        with (
            wave.open(str(ch0_path), "wb") as left_wf,
            wave.open(str(ch1_path), "wb") as right_wf,
        ):
            left_wf.setnchannels(1)
            left_wf.setsampwidth(2)
            left_wf.setframerate(framerate)
            right_wf.setnchannels(1)
            right_wf.setsampwidth(2)
            right_wf.setframerate(framerate)

            chunk_frames = 16000
            while True:
                raw = src.readframes(chunk_frames)
                if not raw:
                    break
                n_samples = len(raw) // 2
                samples = struct.unpack(f"<{n_samples}h", raw)
                left_samples = samples[0::2]
                right_samples = samples[1::2]
                left_wf.writeframes(struct.pack(f"<{len(left_samples)}h", *left_samples))
                right_wf.writeframes(struct.pack(f"<{len(right_samples)}h", *right_samples))

    return ch0_path, ch1_path


def has_audio_energy(wav_path: Path, rms_threshold: float = 120.0) -> bool:
    """Skip silent stereo channels before sending them to Groq (prevents empty hallucinations)."""
    try:
        with wave.open(str(wav_path), "rb") as wf:
            if wf.getsampwidth() != 2 or wf.getnframes() == 0:
                return True
            sample_count = 0
            sum_sq = 0.0
            while True:
                raw = wf.readframes(16000)
                if not raw:
                    break
                count = len(raw) // 2
                samples = struct.unpack(f"<{count}h", raw)
                for s in samples:
                    sum_sq += s * s
                sample_count += count
            if sample_count == 0:
                return False
            rms = (sum_sq / sample_count) ** 0.5
            return rms >= rms_threshold
    except Exception:
        return True


def _format_ms(ms: int) -> str:
    total_sec = max(0, int(ms // 1000))
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def save_uploaded_recording(
    db: Session,
    meeting: Meeting,
    *,
    filename: str,
    content_bytes: bytes,
    client_upload_id: Optional[str] = None,
    duration_seconds: Optional[float] = None,
) -> Tuple[dict, bool]:
    """Persist an uploaded meeting recording and prevent duplicates via upload ID or content hash.

    Returns (job_meta, is_duplicate).
    """
    ext = Path(filename or "recording.wav").suffix.lower() or ".wav"
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(
            f"Unsupported audio format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}."
        )
    max_bytes = settings.max_recording_upload_mb * 1024 * 1024
    if len(content_bytes) > max_bytes:
        raise ValueError(
            f"Recording exceeds max upload size ({settings.max_recording_upload_mb} MB)."
        )
    if len(content_bytes) < 64:
        raise ValueError("Uploaded audio file is empty or too short to transcribe.")
    if not validate_audio_magic_bytes(ext, content_bytes[:32]):
        raise ValueError(
            f"File content does not match a valid {ext.upper().lstrip('.')} audio file."
        )

    content_hash = hashlib.sha256(content_bytes).hexdigest()
    clean_upload_id = (client_upload_id or "").strip()[:120] or content_hash[:24]
    existing_meta = read_job_meta(meeting.id)
    is_active_or_done = existing_meta.get("status") in {"queued", "processing", "completed"}
    if is_active_or_done and existing_meta.get("recording_filename"):
        same_upload_id = existing_meta.get("client_upload_id") == clean_upload_id
        same_content = (
            bool(existing_meta.get("content_hash"))
            and existing_meta.get("content_hash") == content_hash
        )
        if same_upload_id or same_content:
            return existing_meta, True

    safe_name = f"recording_{clean_upload_id[:16]}{ext}"
    dest = _meeting_dir(meeting.id) / safe_name
    dest.write_bytes(content_bytes)

    channels, sample_rate, _sampwidth, wav_duration = (None, None, None, None)
    if ext == ".wav":
        channels, sample_rate, _sampwidth, wav_duration = inspect_wav_header(dest)

    final_duration = int(round(wav_duration or duration_seconds or 0)) or None
    meeting.transcription_status = "queued"
    meeting.stt_provider = "groq"
    if final_duration:
        meeting.duration_seconds = final_duration
    meeting.ended_at = utc_now()
    meeting.updated_at = utc_now()
    db.commit()

    meta = write_job_meta(
        meeting.id,
        {
            "status": "queued",
            "progress": 5,
            "stage": "queued_for_transcription",
            "error": None,
            "client_upload_id": clean_upload_id,
            "content_hash": content_hash,
            "recording_filename": safe_name,
            "recording_size_bytes": len(content_bytes),
            "channels": channels,
            "sample_rate": sample_rate,
            "duration_seconds": final_duration,
            "utterance_count": 0,
            "stt_provider": "groq",
            "detected_language": None,
            "gemini_status": "pending",
        },
    )
    return meta, False


def _run_transcription_worker(meeting_id: int, run_gemini: bool = True) -> None:
    """Post-meeting Groq Whisper API transcription worker thread."""
    meta = read_job_meta(meeting_id)
    rec_name = meta.get("recording_filename")
    if not rec_name:
        write_job_meta(
            meeting_id,
            {
                "status": "failed",
                "progress": 0,
                "stage": "failed",
                "error": "No uploaded recording file found.",
            },
        )
        return

    rec_path = _meeting_dir(meeting_id) / rec_name
    if not rec_path.exists():
        write_job_meta(
            meeting_id,
            {
                "status": "failed",
                "progress": 0,
                "stage": "failed",
                "error": "Recording file missing on disk.",
            },
        )
        return

    if not groq_transcription.is_groq_configured():
        err_msg = (
            "GROQ_API_KEY is not configured in backend/.env. "
            "Add your Groq API key to backend/.env and click Retry Transcription. "
            "Your recording is safely stored."
        )
        db = SessionLocal()
        try:
            m = db.get(Meeting, meeting_id)
            if m:
                m.transcription_status = "failed"
                m.stt_provider = "groq"
                m.updated_at = utc_now()
                db.commit()
        finally:
            db.close()
        write_job_meta(
            meeting_id,
            {
                "status": "failed",
                "progress": 0,
                "stage": "missing_api_key",
                "stt_provider": "groq",
                "error": err_msg,
            },
        )
        return

    db = SessionLocal()
    try:
        meeting = db.get(Meeting, meeting_id)
        if not meeting:
            write_job_meta(
                meeting_id,
                {"status": "failed", "progress": 0, "stage": "failed", "error": "Meeting not found."},
            )
            return

        meeting.transcription_status = "processing"
        meeting.stt_provider = "groq"
        meeting.updated_at = utc_now()
        db.commit()

        write_job_meta(
            meeting_id,
            {
                "status": "processing",
                "progress": 10,
                "stage": "transcribing_groq",
                "stt_provider": "groq",
                "error": None,
            },
        )

        def _on_progress(stage: str, pct: int, count: int) -> None:
            write_job_meta(
                meeting_id,
                {
                    "status": "processing",
                    "progress": pct,
                    "stage": stage,
                    "stt_provider": "groq",
                    "utterance_count": count,
                },
            )

        groq_result = groq_transcription.transcribe_audio_file(
            rec_path,
            context_label=f"meeting:{meeting_id}",
            progress_cb=_on_progress,
            split_stereo=True,
        )
        utterances = groq_result.utterances
        detected_language = groq_result.detected_language

        # Persist finalized TranscriptChunk rows
        db.execute(delete(TranscriptChunk).where(TranscriptChunk.meeting_id == meeting.id))
        for seq, u in enumerate(utterances, start=1):
            db.add(
                TranscriptChunk(
                    workspace_id=meeting.workspace_id,
                    meeting_id=meeting.id,
                    seq=seq,
                    channel=u["channel"],
                    speaker=u["speaker"],
                    text=u["text"],
                    start_ms=u["start_ms"],
                    end_ms=u["end_ms"],
                    is_final=True,
                    confidence=None,
                    provider="groq",
                )
            )
        db.commit()

        if not utterances:
            meeting.transcription_status = "completed"
            meeting.status = "completed"
            meeting.updated_at = utc_now()
            db.commit()
            write_job_meta(
                meeting_id,
                {
                    "status": "completed",
                    "progress": 100,
                    "stage": "completed_no_speech",
                    "stt_provider": "groq",
                    "detected_language": detected_language,
                    "utterance_count": 0,
                    "gemini_status": "skipped",
                },
            )
            return

        # Assemble final transcript text into a Source record linked to project & client
        write_job_meta(
            meeting_id,
            {"status": "processing", "progress": 88, "stage": "saving_transcript"},
        )
        lines = [f"[{_format_ms(u['start_ms'])}] {u['speaker']}: {u['text']}" for u in utterances]
        speakers_seen = list(dict.fromkeys(u["speaker"] for u in utterances))
        full_text = "\n".join(lines)
        content_hash = hashlib.sha256(full_text.encode("utf-8")).hexdigest()

        source = db.get(Source, meeting.source_id) if meeting.source_id else None
        if source:
            source.raw_content = full_text
            source.original_content = full_text
            source.participants = ", ".join(speakers_seen)[:500]
            source.speakers_json = json.dumps(speakers_seen)
            source.content_hash = content_hash
        else:
            source = Source(
                project_id=meeting.project_id,
                client_id=meeting.client_id,
                title=f"{meeting.title} (Groq Transcript)"[:200],
                source_type="manual_transcript",
                participants=", ".join(speakers_seen)[:500],
                raw_content=full_text,
                original_content=full_text,
                external_ref=f"groq-meeting:{meeting.id}:{meta.get('client_upload_id', 'v1')}"[:500],
                meeting_title=meeting.title[:250],
                meeting_date=meeting.start_time.date() if meeting.start_time else None,
                meeting_ref=meeting.calendar_event_id or meeting.meeting_code or f"meeting-{meeting.id}",
                file_format="groq-whisper",
                content_hash=content_hash,
                speakers_json=json.dumps(speakers_seen),
            )
            db.add(source)
            db.flush()
            meeting.source_id = source.id

        lang_suffix = f", language: {detected_language}" if detected_language else ""
        workspace_service.log_activity(
            db,
            workspace_id=meeting.workspace_id,
            project_id=meeting.project_id,
            client_id=meeting.client_id,
            entity_type="meeting",
            entity_id=meeting.id,
            action="transcript_completed",
            summary=(
                f"Post-meeting Groq Whisper ({groq_result.model}) transcribed '{meeting.title}' "
                f"({len(utterances)} utterances{lang_suffix})."
            ),
        )
        db.commit()
        db.refresh(source)

        gemini_status = "skipped"
        if run_gemini:
            write_job_meta(
                meeting_id,
                {"status": "processing", "progress": 94, "stage": "running_gemini_analysis"},
            )
            try:
                analysis = transcript_service.extract_suggestions_for_source(db, source.id)
                gemini_status = analysis.status if analysis else "skipped"
            except Exception as exc:
                logger.warning(
                    "Gemini analysis failed for meeting %s: %s", meeting_id, type(exc).__name__
                )
                gemini_status = "failed"

        meeting.transcription_status = "completed"
        meeting.status = "completed"
        meeting.updated_at = utc_now()
        db.commit()

        write_job_meta(
            meeting_id,
            {
                "status": "completed",
                "progress": 100,
                "stage": "completed",
                "error": None,
                "stt_provider": "groq",
                "detected_language": detected_language,
                "utterance_count": len(utterances),
                "gemini_status": gemini_status,
                "source_id": source.id,
            },
        )
    except Exception as exc:
        logger.warning("Transcription failed for meeting %s: %s", meeting_id, type(exc).__name__)
        try:
            m = db.get(Meeting, meeting_id)
            if m:
                m.transcription_status = "failed"
                m.updated_at = utc_now()
                db.commit()
        except Exception:
            pass
        stage = (
            "missing_api_key"
            if isinstance(exc, groq_transcription.GroqConfigError)
            else "failed"
        )
        error_msg = (
            str(exc)
            if isinstance(exc, groq_transcription.GroqTranscriptionError)
            else f"Transcription error: {exc}"
        )
        write_job_meta(
            meeting_id,
            {
                "status": "failed",
                "progress": 0,
                "stage": stage,
                "stt_provider": "groq",
                "error": error_msg,
            },
        )
    finally:
        db.close()
        with _job_lock:
            _active_threads.pop(meeting_id, None)


def start_transcription_job(meeting_id: int, *, run_gemini: bool = True) -> dict:
    """Launch post-meeting Groq Whisper transcription in a background daemon thread."""
    with _job_lock:
        existing = _active_threads.get(meeting_id)
        if existing and existing.is_alive():
            return read_job_meta(meeting_id)

        meta = write_job_meta(
            meeting_id,
            {
                "status": "queued",
                "progress": 5,
                "stage": "queued_for_transcription",
                "stt_provider": "groq",
                "error": None,
            },
        )
        t = threading.Thread(
            target=_run_transcription_worker,
            args=(meeting_id, run_gemini),
            name=f"groq-meeting-{meeting_id}",
            daemon=True,
        )
        _active_threads[meeting_id] = t
        t.start()
        return meta
