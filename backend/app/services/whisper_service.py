from __future__ import annotations

import hashlib
import importlib.util
import json
import logging
import shutil
import struct
import tempfile
import threading
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.db.session import SessionLocal
from app.models.live import TranscriptChunk
from app.models.meeting import Meeting
from app.models.source import Source
from app.services import groq_transcription, transcript_service, whisper_bootstrap, workspace_service

logger = logging.getLogger(__name__)

_ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".flac", ".aac", ".mp4"}
_job_lock = threading.RLock()
_active_threads: Dict[int, threading.Thread] = {}


def _validate_audio_magic_bytes(ext: str, header: bytes) -> bool:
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


def is_faster_whisper_installed() -> bool:
    """Return True only when the local faster-whisper package is genuinely importable."""
    return whisper_bootstrap.is_faster_whisper_installed()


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
            "recording_filename": None,
            "recording_size_bytes": 0,
            "channels": None,
            "sample_rate": None,
            "duration_seconds": None,
            "utterance_count": 0,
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

    Uses Python stdlib only — zero ffmpeg dependency required on Windows.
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


def _has_audio_energy(wav_path: Path, rms_threshold: float = 120.0) -> bool:
    """Fast check so silent channels aren't needlessly fed to Whisper (prevents hallucinations)."""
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


def _load_wav_as_float32(wav_path: Path):
    """Load a 16 kHz 16-bit mono PCM WAV directly into normalized float32 numpy array.

    Avoids PyAV decode_audio version mismatches (e.g. av>=16 removing metadata_errors).
    """
    import numpy as np

    with wave.open(str(wav_path), "rb") as wf:
        if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != 16000:
            return str(wav_path), None
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return samples, float(len(samples)) / 16000.0


def decode_audio_to_float32(audio_path: Path, sampling_rate: int = 16000):
    """Decode any audio file (WAV/MP3/M4A/OGG/FLAC/WEBM/AAC/MP4) to 16 kHz mono float32.

    Uses PyAV directly without the removed `metadata_errors` kwarg so faster-whisper 1.2.x
    works cleanly with PyAV 16+ (including 19.x) and requires no external ffmpeg binary.
    """
    import numpy as np

    # Fast path for standard 16 kHz 16-bit mono WAV
    if audio_path.suffix.lower() == ".wav":
        try:
            data, dur = _load_wav_as_float32(audio_path)
            if dur is not None:
                return data, dur
        except Exception:
            pass

    import av

    resampler = av.audio.resampler.AudioResampler(
        format="s16",
        layout="mono",
        rate=sampling_rate,
    )
    chunks = []
    with av.open(str(audio_path), mode="r") as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            raise ValueError(f"No audio stream found in '{audio_path.name}'.")
        stream = audio_streams[0]
        for frame in container.decode(stream):
            resampled_frames = resampler.resample(frame)
            if not isinstance(resampled_frames, list):
                resampled_frames = [resampled_frames] if resampled_frames is not None else []
            for rf in resampled_frames:
                arr = rf.to_ndarray()
                chunks.append(arr.reshape(-1))
        # Flush any buffered samples in the resampler
        flushed = resampler.resample(None)
        if not isinstance(flushed, list):
            flushed = [flushed] if flushed is not None else []
        for rf in flushed:
            arr = rf.to_ndarray()
            chunks.append(arr.reshape(-1))

    if not chunks:
        return np.zeros(0, dtype=np.float32), 0.0

    pcm_int16 = np.concatenate(chunks).astype(np.float32) / 32768.0
    return pcm_int16, float(len(pcm_int16)) / float(sampling_rate)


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
    """Persist an uploaded meeting recording and prevent duplicate uploads via client_upload_id.

    Returns (job_meta, is_duplicate).
    """
    ext = Path(filename or "recording.wav").suffix.lower() or ".wav"
    if ext not in _ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(
            f"Unsupported audio format '{ext}'. Allowed: {', '.join(sorted(_ALLOWED_AUDIO_EXTENSIONS))}."
        )
    max_bytes = settings.max_recording_upload_mb * 1024 * 1024
    if len(content_bytes) > max_bytes:
        raise ValueError(
            f"Recording exceeds max upload size ({settings.max_recording_upload_mb} MB)."
        )
    if len(content_bytes) < 64:
        raise ValueError("Uploaded audio file is empty or too short to transcribe.")
    if not _validate_audio_magic_bytes(ext, content_bytes[:32]):
        raise ValueError(
            f"File content does not match a valid {ext.upper().lstrip('.')} audio file."
        )

    content_hash = hashlib.sha256(content_bytes).hexdigest()
    clean_upload_id = (client_upload_id or "").strip()[:120] or content_hash[:24]
    existing_meta = read_job_meta(meeting.id)
    is_active_or_done = existing_meta.get("status") in {"queued", "processing", "completed"}
    if is_active_or_done and existing_meta.get("recording_filename"):
        same_upload_id = existing_meta.get("client_upload_id") == clean_upload_id
        same_content = bool(existing_meta.get("content_hash")) and existing_meta.get("content_hash") == content_hash
        if same_upload_id or same_content:
            return existing_meta, True

    safe_name = f"recording_{clean_upload_id[:16]}{ext}"
    dest = _meeting_dir(meeting.id) / safe_name
    dest.write_bytes(content_bytes)

    channels, sample_rate, _sampwidth, wav_duration = (None, None, None, None)
    if ext == ".wav":
        channels, sample_rate, _sampwidth, wav_duration = inspect_wav_header(dest)

    final_duration = int(round(wav_duration or duration_seconds or 0)) or None
    provider = (settings.stt_provider or "groq").strip().lower()
    meeting.transcription_status = "queued"
    meeting.stt_provider = provider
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
            "stt_provider": provider,
            "detected_language": None,
            "gemini_status": "pending",
        },
    )
    return meta, False


def _run_transcription_worker(meeting_id: int, run_gemini: bool = True) -> None:
    """Post-meeting transcription worker supporting Groq Whisper (primary) and local Faster-Whisper."""
    meta = read_job_meta(meeting_id)
    rec_name = meta.get("recording_filename")
    if not rec_name:
        write_job_meta(
            meeting_id,
            {"status": "failed", "progress": 0, "stage": "failed", "error": "No uploaded recording file found."},
        )
        return

    rec_path = _meeting_dir(meeting_id) / rec_name
    if not rec_path.exists():
        write_job_meta(
            meeting_id,
            {"status": "failed", "progress": 0, "stage": "failed", "error": "Recording file missing on disk."},
        )
        return

    provider = (settings.stt_provider or "groq").strip().lower()

    if provider == "groq":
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
                {"status": "failed", "progress": 0, "stage": "missing_api_key", "stt_provider": "groq", "error": err_msg},
            )
            return
    elif not is_faster_whisper_installed():
        err_msg = (
            "Local Faster-Whisper is not installed in backend/.venv. "
            "Install it with: pip install faster-whisper (or switch STT_PROVIDER=groq) — then click Retry Transcription. "
            "Your recording is safely stored locally."
        )
        db = SessionLocal()
        try:
            m = db.get(Meeting, meeting_id)
            if m:
                m.transcription_status = "failed"
                m.stt_provider = "faster-whisper"
                m.updated_at = utc_now()
                db.commit()
        finally:
            db.close()
        write_job_meta(
            meeting_id,
            {"status": "failed", "progress": 0, "stage": "missing_dependency", "stt_provider": "faster-whisper", "error": err_msg},
        )
        return

    db = SessionLocal()
    temp_dir: Optional[Path] = None
    try:
        meeting = db.get(Meeting, meeting_id)
        if not meeting:
            write_job_meta(
                meeting_id,
                {"status": "failed", "progress": 0, "stage": "failed", "error": "Meeting not found."},
            )
            return

        meeting.transcription_status = "processing"
        meeting.stt_provider = provider
        meeting.updated_at = utc_now()
        db.commit()

        detected_language: Optional[str] = None
        if provider == "groq":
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
            provider_display = f"Groq Whisper ({groq_result.model})"
            source_file_format = "groq-whisper"
            source_title_suffix = "Groq Transcript"
        else:
            write_job_meta(
                meeting_id,
                {
                    "status": "processing",
                    "progress": 10,
                    "stage": "loading_whisper_model",
                    "stt_provider": "faster-whisper",
                    "error": None,
                },
            )

            # Ensure pinned model is cached locally in backend/models/whisper (downloads once if needed)
            model_path = whisper_bootstrap.ensure_model_ready(verify_load=False)
            device, compute_type = whisper_bootstrap.detect_compute_device(settings.whisper_device)

            from faster_whisper import WhisperModel  # type: ignore[import-not-found]

            model = WhisperModel(
                str(model_path),
                device=device,
                compute_type=compute_type,
            )

            channels, _sr, sampwidth, duration = inspect_wav_header(rec_path)
            targets: List[Tuple[int, str, Path]] = []
            if rec_path.suffix.lower() == ".wav" and channels == 2 and sampwidth == 2:
                temp_dir = Path(tempfile.mkdtemp(prefix=f"br_whisper_{meeting_id}_"))
                ch0, ch1 = split_stereo_wav_to_mono(rec_path, temp_dir)
                if _has_audio_energy(ch0):
                    targets.append((0, "Client", ch0))
                if _has_audio_energy(ch1):
                    targets.append((1, "You (Freelancer)", ch1))
            else:
                targets.append((0, "Speaker", rec_path))

            utterances = []
            total_targets = max(1, len(targets))
            for t_idx, (ch_num, speaker, audio_path) in enumerate(targets):
                stage_label = f"transcribing_{'client_channel' if ch_num == 0 else 'mic_channel'}"
                base_pct = 15 + int((t_idx / total_targets) * 65)
                span_pct = int(65 / total_targets)
                write_job_meta(
                    meeting_id,
                    {"status": "processing", "progress": base_pct, "stage": stage_label},
                )
                kwargs = {"vad_filter": True}
                if settings.whisper_language:
                    kwargs["language"] = settings.whisper_language

                audio_input, known_dur = decode_audio_to_float32(audio_path, sampling_rate=16000)

                segments, info = model.transcribe(audio_input, **kwargs)
                seg_duration = max(1.0, float(getattr(info, "duration", 0.0) or known_dur or duration or 1.0))

                for seg in segments:
                    text = (seg.text or "").strip()
                    if not text:
                        continue
                    start_ms = int(float(seg.start) * 1000)
                    end_ms = int(float(seg.end) * 1000)
                    utterances.append(
                        {
                            "channel": ch_num,
                            "speaker": speaker,
                            "text": text,
                            "start_ms": start_ms,
                            "end_ms": max(start_ms + 200, end_ms),
                        }
                    )
                    frac = min(1.0, float(seg.end) / seg_duration)
                    write_job_meta(
                        meeting_id,
                        {
                            "status": "processing",
                            "progress": min(82, base_pct + int(frac * span_pct)),
                            "stage": stage_label,
                            "utterance_count": len(utterances),
                        },
                    )

            utterances.sort(key=lambda u: (u["start_ms"], u["channel"]))
            provider_display = "Faster-Whisper"
            source_file_format = "whisper"
            source_title_suffix = "Faster-Whisper Transcript"

        # Persist real TranscriptChunk records cleanly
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
                    provider=provider,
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
                    "stt_provider": provider,
                    "detected_language": detected_language,
                    "utterance_count": 0,
                    "gemini_status": "skipped",
                },
            )
            return

        # Assemble final transcript text into a Source record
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
                title=f"{meeting.title} ({source_title_suffix})"[:200],
                source_type="manual_transcript",
                participants=", ".join(speakers_seen)[:500],
                raw_content=full_text,
                original_content=full_text,
                external_ref=f"{provider}-meeting:{meeting.id}:{meta.get('client_upload_id', 'v1')}"[:500],
                meeting_title=meeting.title[:250],
                meeting_date=meeting.start_time.date() if meeting.start_time else None,
                meeting_ref=meeting.calendar_event_id or meeting.meeting_code or f"meeting-{meeting.id}",
                file_format=source_file_format,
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
                f"Post-meeting {provider_display} transcribed '{meeting.title}' "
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
                logger.warning("Gemini analysis failed for meeting %s: %s", meeting_id, type(exc).__name__)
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
                "stt_provider": provider,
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
        stage = "missing_api_key" if isinstance(exc, groq_transcription.GroqConfigError) else "failed"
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
                "stt_provider": provider,
                "error": error_msg,
            },
        )
    finally:
        db.close()
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        with _job_lock:
            _active_threads.pop(meeting_id, None)


def start_transcription_job(meeting_id: int, *, run_gemini: bool = True) -> dict:
    """Launch post-meeting Faster-Whisper transcription in a background daemon thread."""
    with _job_lock:
        existing = _active_threads.get(meeting_id)
        if existing and existing.is_alive():
            return read_job_meta(meeting_id)

        meta = write_job_meta(
            meeting_id,
            {"status": "queued", "progress": 5, "stage": "queued_for_transcription", "error": None},
        )
        t = threading.Thread(
            target=_run_transcription_worker,
            args=(meeting_id, run_gemini),
            name=f"whisper-meeting-{meeting_id}",
            daemon=True,
        )
        _active_threads[meeting_id] = t
        t.start()
        return meta
