"""Shared Groq Whisper transcription service for BriefReady.

Used by BOTH:
1. Audio Calls / uploaded recordings (`audio_service.py`)
2. Google Meet browser extension recordings (`meeting_audio_service.py`)

Features:
- Official Groq Audio Transcriptions endpoint (`whisper-large-v3`)
- API key strictly read from backend environment settings (never exposed or logged)
- Automatic PyAV (embedded FFmpeg) chunking for recordings exceeding the upload safety limit
- Overlap window + Unicode-aware boundary deduplication (English, Hindi, Hinglish, etc.)
- Dual-channel stereo WAV support for honest channel-based speaker attribution
- Exponential backoff retries for rate limits (429), 5xx, and transient network errors
- Guaranteed cleanup of temporary chunk files
"""

from __future__ import annotations

import logging
import mimetypes
import random
import re
import shutil
import tempfile
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import httpx
import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)

# Groq documents a 25 MB hard upload limit per request on the Whisper API.
GROQ_HARD_LIMIT_BYTES = 25 * 1024 * 1024
GROQ_SUPPORTED_EXTENSIONS = {
    ".flac",
    ".mp3",
    ".mp4",
    ".mpeg",
    ".mpga",
    ".m4a",
    ".ogg",
    ".opus",
    ".wav",
    ".webm",
}
GROQ_CONTENT_TYPES: Dict[str, str] = {
    ".flac": "audio/flac",
    ".mp3": "audio/mpeg",
    ".mp4": "audio/mp4",
    ".mpeg": "audio/mpeg",
    ".mpga": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
}

CHUNK_SAMPLE_RATE = 16000
CHUNK_MP3_BITRATE = 64000  # 64 kbps mono -> ~0.48 MB/min (~4.8 MB per 10-min chunk)
LOW_MP3_BITRATE = 32000  # fallback if a chunk still nears the limit
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
WORD_SPLIT_RE = re.compile(r"[^\w\u0900-\u097F]+", re.UNICODE)

ProgressCallback = Callable[[str, int, int], None]  # (stage, progress_pct, utterance_count)


class GroqTranscriptionError(RuntimeError):
    """Base exception for Groq transcription errors with safe user-facing messages."""


class GroqConfigError(GroqTranscriptionError):
    """Raised when GROQ_API_KEY is missing or rejected."""


class GroqPayloadTooLargeError(GroqTranscriptionError):
    """Raised when an audio file or chunk exceeds Groq's upload limit."""


@dataclass
class AudioChunkSpec:
    path: Path
    index: int
    start_sec: float
    duration_sec: float
    overlap_sec: float = 0.0
    is_temp: bool = False


@dataclass
class GroqTranscriptionResult:
    utterances: List[dict] = field(default_factory=list)
    detected_language: Optional[str] = None
    duration_seconds: float = 0.0
    provider: str = "groq"
    model: str = "whisper-large-v3"
    chunks_processed: int = 1


def is_groq_configured() -> bool:
    """Return True when a non-empty GROQ_API_KEY is present in backend settings."""
    return bool((settings.groq_api_key or "").strip())


def format_ms(ms: int) -> str:
    total_sec = max(0, int(ms // 1000))
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def _safe_limit_bytes() -> int:
    configured = int(max(0.02, float(settings.groq_max_file_mb or 20.0)) * 1024 * 1024)
    # Never exceed 24 MB (keep >= 1 MB safety margin under Groq's 25 MB hard cap).
    return min(configured, GROQ_HARD_LIMIT_BYTES - 1024 * 1024)


def _sanitize_error_detail(response: httpx.Response, api_key: str) -> str:
    """Extract a clean error message from Groq without leaking credentials."""
    detail = ""
    try:
        body = response.json()
        err = body.get("error")
        if isinstance(err, dict):
            detail = str(err.get("message") or err.get("type") or "").strip()
        elif isinstance(err, str):
            detail = err.strip()
        elif isinstance(body.get("message"), str):
            detail = body["message"].strip()
    except Exception:
        detail = (response.text or "").strip()[:240]

    if api_key and api_key in detail:
        detail = detail.replace(api_key, "[REDACTED]")
    return detail[:300] if detail else f"HTTP {response.status_code}"


def _parse_retry_after(header_value: Optional[str]) -> Optional[float]:
    if not header_value:
        return None
    try:
        val = float(header_value.strip())
        if val > 0:
            return min(val, 60.0)
    except ValueError:
        return None
    return None


def _encode_pcm_to_mp3(
    pcm_samples: np.ndarray,
    out_path: Path,
    *,
    sample_rate: int = CHUNK_SAMPLE_RATE,
    bit_rate: int = CHUNK_MP3_BITRATE,
) -> None:
    """Encode 1D mono int16 numpy PCM samples into an MP3 file using PyAV (embedded FFmpeg)."""
    import av  # type: ignore[import-not-found]

    if pcm_samples.dtype != np.int16:
        pcm_samples = pcm_samples.astype(np.int16)

    with av.open(str(out_path), mode="w", format="mp3") as container:
        stream = container.add_stream("libmp3lame", rate=sample_rate)
        target_ctx = getattr(stream, "cctx", stream)
        target_ctx.bit_rate = bit_rate
        target_ctx.layout = "mono"
        target_ctx.format = "s16p"

        fifo = av.audio.fifo.AudioFifo()
        resampler = av.audio.resampler.AudioResampler(
            format="s16p", layout="mono", rate=sample_rate
        )
        step = 16000  # feed 1s slices into AudioFifo
        pts = 0
        for offset in range(0, len(pcm_samples), step):
            block = np.ascontiguousarray(pcm_samples[offset : offset + step])
            frame = av.AudioFrame.from_ndarray(block.reshape(1, -1), format="s16", layout="mono")
            frame.sample_rate = sample_rate
            frame.pts = pts
            pts += block.shape[0]
            resampled = resampler.resample(frame)
            if not isinstance(resampled, list):
                resampled = [resampled] if resampled is not None else []
            for rf in resampled:
                fifo.write(rf)

        flushed = resampler.resample(None)
        if not isinstance(flushed, list):
            flushed = [flushed] if flushed is not None else []
        for rf in flushed:
            fifo.write(rf)

        frame_size = stream.codec_context.frame_size or 1152
        while fifo.samples >= frame_size:
            out_frame = fifo.read(frame_size)
            if out_frame is not None:
                for packet in stream.encode(out_frame):
                    container.mux(packet)

        remaining = fifo.read()
        if remaining is not None and remaining.samples > 0:
            for packet in stream.encode(remaining):
                container.mux(packet)

        for packet in stream.encode(None):
            container.mux(packet)


def split_audio_into_chunks(
    audio_path: Path,
    temp_dir: Path,
    *,
    safe_limit_bytes: Optional[int] = None,
    chunk_seconds: Optional[int] = None,
    overlap_seconds: Optional[float] = None,
    force_transcode: bool = False,
) -> Tuple[List[AudioChunkSpec], float]:
    """Return chronological AudioChunkSpec items guaranteed to fit Groq's upload limit.

    If `audio_path` is already a Groq-supported format within `safe_limit_bytes`
    (and `force_transcode` is False), it is returned directly without re-encoding.
    Otherwise, PyAV streams, resamples to 16 kHz mono, and encodes compact MP3 chunks
    with overlap so no words are lost at boundaries.
    """
    import av  # type: ignore[import-not-found]

    if not audio_path.exists():
        raise GroqTranscriptionError("Audio file could not be found on disk.")

    file_size = audio_path.stat().st_size
    if file_size == 0:
        raise GroqTranscriptionError("Audio file is empty.")

    limit = safe_limit_bytes if safe_limit_bytes is not None else _safe_limit_bytes()
    ext = audio_path.suffix.lower()

    if not force_transcode and file_size <= limit and ext in GROQ_SUPPORTED_EXTENSIONS:
        return [AudioChunkSpec(path=audio_path, index=0, start_sec=0.0, duration_sec=0.0, overlap_sec=0.0, is_temp=False)], 0.0

    # Derive chunk duration conservatively from both configured target and size limit
    bytes_per_sec = CHUNK_MP3_BITRATE / 8.0
    max_dur_for_limit = max(5.0, (limit * 0.72) / bytes_per_sec)
    target_dur = float(chunk_seconds if chunk_seconds is not None else (settings.groq_chunk_seconds or 600))
    eff_chunk_sec = max(5.0, min(target_dur, max_dur_for_limit))
    target_overlap = float(
        overlap_seconds if overlap_seconds is not None else settings.groq_chunk_overlap_seconds
    )
    eff_overlap_sec = max(0.0, min(target_overlap, eff_chunk_sec * 0.25))

    chunk_samples = int(eff_chunk_sec * CHUNK_SAMPLE_RATE)
    overlap_samples = int(eff_overlap_sec * CHUNK_SAMPLE_RATE)
    step_samples = max(CHUNK_SAMPLE_RATE, chunk_samples - overlap_samples)

    chunks: List[AudioChunkSpec] = []
    buffered_parts: List[np.ndarray] = []
    buffered_len = 0
    chunk_start_sample = 0
    total_samples = 0

    def _emit_chunk(pcm_slice: np.ndarray, start_sample: int, ov_sec: float) -> None:
        idx = len(chunks)
        out_path = temp_dir / f"chunk_{idx:04d}.mp3"
        _encode_pcm_to_mp3(pcm_slice, out_path, sample_rate=CHUNK_SAMPLE_RATE, bit_rate=CHUNK_MP3_BITRATE)
        if out_path.stat().st_size > limit:
            # Re-encode at lower bitrate as a safety fallback
            _encode_pcm_to_mp3(pcm_slice, out_path, sample_rate=CHUNK_SAMPLE_RATE, bit_rate=LOW_MP3_BITRATE)
        if out_path.stat().st_size > limit:
            # Final safeguard: split this chunk in half recursively
            mid = len(pcm_slice) // 2
            if mid < CHUNK_SAMPLE_RATE:
                raise GroqPayloadTooLargeError(
                    f"Audio chunk {idx + 1} still exceeds {limit / (1024 * 1024):.2f} MB limit."
                )
            out_path.unlink(missing_ok=True)
            _emit_chunk(pcm_slice[: mid + min(overlap_samples, mid // 2)], start_sample, ov_sec)
            _emit_chunk(pcm_slice[mid:], start_sample + mid, eff_overlap_sec)
            return
        chunks.append(
            AudioChunkSpec(
                path=out_path,
                index=idx,
                start_sec=start_sample / float(CHUNK_SAMPLE_RATE),
                duration_sec=len(pcm_slice) / float(CHUNK_SAMPLE_RATE),
                overlap_sec=ov_sec,
                is_temp=True,
            )
        )

    def _flush_buffered() -> Tuple[np.ndarray, int]:
        if not buffered_parts:
            return np.zeros(0, dtype=np.int16), 0
        merged = buffered_parts[0] if len(buffered_parts) == 1 else np.concatenate(buffered_parts)
        return merged, len(merged)

    try:
        resampler = av.audio.resampler.AudioResampler(
            format="s16", layout="mono", rate=CHUNK_SAMPLE_RATE
        )
        with av.open(str(audio_path), mode="r") as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not audio_streams:
                raise GroqTranscriptionError(f"No audio stream found in '{audio_path.name}'.")
            stream = audio_streams[0]

            def _ingest(arr: np.ndarray) -> None:
                nonlocal buffered_parts, buffered_len, chunk_start_sample, total_samples
                flat = arr.reshape(-1)
                if flat.size == 0:
                    return
                buffered_parts.append(flat)
                buffered_len += int(flat.size)
                total_samples += int(flat.size)

                while buffered_len >= chunk_samples:
                    merged, _ = _flush_buffered()
                    slice_pcm = merged[:chunk_samples]
                    ov = 0.0 if not chunks else eff_overlap_sec
                    _emit_chunk(slice_pcm, chunk_start_sample, ov)
                    remainder = merged[step_samples:]
                    chunk_start_sample += step_samples
                    buffered_parts = [remainder] if remainder.size > 0 else []
                    buffered_len = int(remainder.size)

            for frame in container.decode(stream):
                resampled = resampler.resample(frame)
                if not isinstance(resampled, list):
                    resampled = [resampled] if resampled is not None else []
                for rf in resampled:
                    _ingest(rf.to_ndarray())

            flushed = resampler.resample(None)
            if not isinstance(flushed, list):
                flushed = [flushed] if flushed is not None else []
            for rf in flushed:
                _ingest(rf.to_ndarray())
    except GroqTranscriptionError:
        raise
    except Exception as exc:
        raise GroqTranscriptionError(
            f"Unable to decode or split audio file ({ext or 'unknown'}): {exc}"
        ) from exc

    if buffered_len > 0:
        merged, _ = _flush_buffered()
        # Avoid emitting a tiny <0.1s trailing overlap-only tail if we already emitted chunks
        if not chunks or merged.size > int(max(0.25, eff_overlap_sec + 0.15) * CHUNK_SAMPLE_RATE):
            ov = 0.0 if not chunks else eff_overlap_sec
            _emit_chunk(merged, chunk_start_sample, ov)

    if not chunks:
        raise GroqTranscriptionError("Audio file contains no decodable audio samples.")

    total_duration = total_samples / float(CHUNK_SAMPLE_RATE)
    return chunks, total_duration


def _normalize_words(text: str) -> List[str]:
    return [w for w in WORD_SPLIT_RE.split((text or "").lower().strip()) if w]


def _trim_overlap_prefix(prev_text: str, curr_text: str, max_check_words: int = 12) -> Optional[str]:
    """If the tail of prev_text matches the head of curr_text, return curr_text without the overlap."""
    prev_words = _normalize_words(prev_text)
    curr_raw_tokens = (curr_text or "").strip().split()
    curr_norm = [_normalize_words(tok)[0] if _normalize_words(tok) else "" for tok in curr_raw_tokens]
    if not prev_words or not curr_norm:
        return curr_text

    # Compare clean word-to-index map on curr_raw_tokens
    max_k = min(max_check_words, len(prev_words), len(curr_norm))
    for k in range(max_k, 1, -1):
        if prev_words[-k:] == curr_norm[:k]:
            trimmed = " ".join(curr_raw_tokens[k:]).strip()
            return trimmed
    return curr_text


def _merge_chunk_utterances(existing: List[dict], incoming: List[dict], overlap_start_ms: int, overlap_end_ms: int) -> List[dict]:
    """Append incoming chunk utterances chronologically while deduplicating boundary overlaps."""
    if not existing:
        return list(incoming)
    if not incoming:
        return list(existing)

    merged = list(existing)
    for seg in incoming:
        in_overlap = (
            overlap_end_ms > overlap_start_ms
            and seg["start_ms"] <= overlap_end_ms + 1500
            and seg["end_ms"] >= overlap_start_ms - 1500
        )
        if not in_overlap:
            merged.append(seg)
            continue

        # Check recent segments in the same channel overlapping in time
        seg_words = _normalize_words(seg["text"])
        if not seg_words:
            continue

        duplicate = False
        for prev in reversed(merged[-8:]):
            if prev["channel"] != seg["channel"]:
                continue
            if prev["end_ms"] < seg["start_ms"] - 1500:
                break
            prev_words = _normalize_words(prev["text"])
            if not prev_words:
                continue

            # Exact or containment match in boundary window
            if prev_words == seg_words or (
                len(seg_words) <= len(prev_words) and " ".join(seg_words) in " ".join(prev_words)
            ):
                duplicate = True
                break
            if len(prev_words) < len(seg_words) and " ".join(prev_words) in " ".join(seg_words):
                prev["text"] = seg["text"]
                prev["end_ms"] = max(prev["end_ms"], seg["end_ms"])
                duplicate = True
                break

            # Partial suffix/prefix overlap (e.g. split mid-sentence)
            trimmed = _trim_overlap_prefix(prev["text"], seg["text"])
            if trimmed != seg["text"]:
                if not trimmed:
                    duplicate = True
                    break
                seg = dict(seg)
                seg["text"] = trimmed
                seg["start_ms"] = max(seg["start_ms"], prev["end_ms"])
                seg["end_ms"] = max(seg["start_ms"] + 200, seg["end_ms"])
                seg["timestamp_label"] = format_ms(seg["start_ms"])
                break

        if not duplicate:
            merged.append(seg)

    return merged


def _post_chunk_to_groq(
    chunk: AudioChunkSpec,
    *,
    api_key: str,
    model: str,
    base_url: str,
    language: str,
    timeout_seconds: float,
    max_retries: int,
    context_label: str,
    http_client: Optional[httpx.Client] = None,
) -> dict:
    """Upload one audio chunk to Groq's Whisper API with retry & exponential backoff."""
    file_size = chunk.path.stat().st_size
    if file_size > GROQ_HARD_LIMIT_BYTES:
        raise GroqPayloadTooLargeError(
            f"Audio chunk ({file_size / (1024 * 1024):.2f} MB) exceeds Groq's 25 MB limit."
        )

    ext = chunk.path.suffix.lower()
    content_type = (
        GROQ_CONTENT_TYPES.get(ext)
        or mimetypes.guess_type(chunk.path.name)[0]
        or "audio/mpeg"
    )
    endpoint = f"{base_url.rstrip('/')}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {api_key}"}

    data: Dict[str, str] = {
        "model": model,
        "response_format": "verbose_json",
        "temperature": "0",
    }
    # Preserve original spoken language (English, Hindi, Hinglish, etc.) by auto-detecting
    # unless GROQ_LANGUAGE is explicitly configured.
    if language:
        data["language"] = language

    audio_bytes = chunk.path.read_bytes()
    attempts = max(1, int(max_retries) + 1)

    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=timeout_seconds)
    last_error: Optional[str] = None

    try:
        for attempt in range(1, attempts + 1):
            try:
                files = {"file": (chunk.path.name, audio_bytes, content_type)}
                resp = client.post(endpoint, headers=headers, data=data, files=files)
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_error = f"Network error communicating with Groq API: {type(exc).__name__}"
                logger.warning(
                    "Groq transcription transient failure context=%s chunk=%d attempt=%d/%d error=%s",
                    context_label,
                    chunk.index + 1,
                    attempt,
                    attempts,
                    type(exc).__name__,
                )
                if attempt < attempts:
                    delay = min(15.0, (1.5 * (2 ** (attempt - 1))) + random.uniform(0.0, 0.4))
                    time.sleep(delay)
                    continue
                raise GroqTranscriptionError(
                    f"{last_error}. Please retry transcription."
                ) from exc

            if resp.status_code == 200:
                try:
                    return resp.json()
                except Exception as exc:
                    raise GroqTranscriptionError(
                        "Groq API returned an invalid JSON response."
                    ) from exc

            safe_detail = _sanitize_error_detail(resp, api_key)
            if resp.status_code in {401, 403}:
                logger.error(
                    "Groq auth failure context=%s status=%d", context_label, resp.status_code
                )
                raise GroqConfigError(
                    "Groq API authentication failed. Verify GROQ_API_KEY in backend/.env and retry."
                )
            if resp.status_code == 413:
                raise GroqPayloadTooLargeError(
                    "Audio file was rejected by Groq as too large (limit: 25 MB). "
                    "Lower GROQ_MAX_FILE_MB and retry."
                )
            if resp.status_code not in RETRYABLE_STATUS_CODES:
                logger.error(
                    "Groq request rejected context=%s chunk=%d status=%d",
                    context_label,
                    chunk.index + 1,
                    resp.status_code,
                )
                raise GroqTranscriptionError(
                    f"Groq transcription request failed ({resp.status_code}): {safe_detail}"
                )

            last_error = (
                "Groq API rate limit exceeded"
                if resp.status_code == 429
                else f"Groq API server error ({resp.status_code})"
            )
            logger.warning(
                "Groq retryable status context=%s chunk=%d attempt=%d/%d status=%d",
                context_label,
                chunk.index + 1,
                attempt,
                attempts,
                resp.status_code,
            )
            if attempt < attempts:
                retry_after = _parse_retry_after(resp.headers.get("retry-after"))
                delay = retry_after if retry_after is not None else min(
                    20.0, (1.5 * (2 ** (attempt - 1))) + random.uniform(0.0, 0.4)
                )
                time.sleep(delay)
                continue

        raise GroqTranscriptionError(
            f"{last_error or 'Groq transcription failed'} after {attempts} attempt(s). "
            "Your original recording is preserved — please retry."
        )
    finally:
        if owns_client:
            client.close()


def _parse_groq_segments(payload: dict, *, channel: int, speaker: str, offset_sec: float) -> Tuple[List[dict], Optional[str], float]:
    """Normalize Groq verbose_json output into timestamped BriefReady utterance dicts."""
    raw_lang = payload.get("language")
    detected_language = str(raw_lang).strip() if raw_lang else None
    duration = float(payload.get("duration") or 0.0)
    raw_segments = payload.get("segments") or []

    utterances: List[dict] = []
    if isinstance(raw_segments, list) and raw_segments:
        for seg in raw_segments:
            if not isinstance(seg, dict):
                continue
            text = str(seg.get("text") or "").strip()
            if not text:
                continue
            start_s = max(0.0, float(seg.get("start") or 0.0)) + offset_sec
            end_s = max(start_s + 0.2, float(seg.get("end") or start_s) + offset_sec)
            start_ms = int(round(start_s * 1000))
            end_ms = max(start_ms + 200, int(round(end_s * 1000)))
            utterances.append(
                {
                    "channel": channel,
                    "speaker": speaker,
                    "text": text,
                    "start_ms": start_ms,
                    "end_ms": end_ms,
                    "timestamp_label": format_ms(start_ms),
                    "provider": "groq",
                }
            )
    else:
        full_text = str(payload.get("text") or "").strip()
        if full_text:
            start_ms = int(round(offset_sec * 1000))
            end_ms = max(start_ms + 200, int(round((offset_sec + max(duration, 1.0)) * 1000)))
            utterances.append(
                {
                    "channel": channel,
                    "speaker": speaker,
                    "text": full_text,
                    "start_ms": start_ms,
                    "end_ms": end_ms,
                    "timestamp_label": format_ms(start_ms),
                    "provider": "groq",
                }
            )

    return utterances, detected_language, duration


def transcribe_audio_file(
    audio_path: Path,
    *,
    context_label: str = "audio",
    progress_cb: Optional[ProgressCallback] = None,
    split_stereo: bool = True,
    http_client: Optional[httpx.Client] = None,
) -> GroqTranscriptionResult:
    """Transcribe an audio file (any size) using Groq's Whisper API (`whisper-large-v3`).

    - Preserves original spoken language (English, Hindi, Hinglish, etc.) by auto-detecting
      unless `GROQ_LANGUAGE` is set.
    - For 16-bit 2-channel stereo WAVs (Google Meet dual-channel recordings), splits channels
      so Ch 0 = "Client" and Ch 1 = "You (Freelancer)". For mono/mixed recordings, uses neutral
      "Speaker" without inventing speaker identities.
    - Automatically chunks files exceeding `GROQ_MAX_FILE_MB` (default 20 MB, safely below
      Groq's 25 MB limit) using PyAV and merges chunks chronologically with overlap dedupe.
    - Always deletes temporary audio files before returning or raising.
    """
    api_key = (settings.groq_api_key or "").strip()
    if not api_key:
        raise GroqConfigError(
            "GROQ_API_KEY is not configured in backend/.env. "
            "Add your Groq API key to backend/.env and click Retry — your recording is safely saved."
        )

    if not audio_path.exists():
        raise GroqTranscriptionError("Original audio file could not be found on disk.")

    model = settings.groq_whisper_model or "whisper-large-v3"
    base_url = settings.groq_api_base_url or "https://api.groq.com/openai/v1"
    language = (settings.groq_language or "").strip()
    timeout_seconds = float(settings.groq_timeout_seconds or 120.0)
    max_retries = int(settings.groq_max_retries if settings.groq_max_retries is not None else 3)

    from app.services import meeting_audio_service

    temp_dir = Path(tempfile.mkdtemp(prefix="br_groq_"))
    try:
        targets: List[Tuple[int, str, Path]] = []
        if split_stereo and audio_path.suffix.lower() == ".wav":
            ch, _sr, sampwidth, _dur = meeting_audio_service.inspect_wav_header(audio_path)
            if ch == 2 and sampwidth == 2:
                ch0, ch1 = meeting_audio_service.split_stereo_wav_to_mono(audio_path, temp_dir)
                if meeting_audio_service.has_audio_energy(ch0):
                    targets.append((0, "Client", ch0))
                if meeting_audio_service.has_audio_energy(ch1):
                    targets.append((1, "You (Freelancer)", ch1))
                if not targets:
                    return GroqTranscriptionResult(
                        utterances=[],
                        detected_language=None,
                        duration_seconds=float(_dur or 0.0),
                        provider="groq",
                        model=model,
                        chunks_processed=0,
                    )
            else:
                targets.append((0, "Speaker", audio_path))
        else:
            targets.append((0, "Speaker", audio_path))

        all_utterances: List[dict] = []
        detected_language: Optional[str] = None
        max_duration = 0.0
        total_chunks_processed = 0
        total_targets = max(1, len(targets))

        for t_idx, (ch_num, speaker, target_path) in enumerate(targets):
            target_base_pct = 15 + int((t_idx / total_targets) * 65)
            target_span_pct = max(10, int(65 / total_targets))
            limit_bytes = _safe_limit_bytes()
            needs_chunking = (
                target_path.stat().st_size > limit_bytes
                or target_path.suffix.lower() not in GROQ_SUPPORTED_EXTENSIONS
            )

            if needs_chunking and progress_cb:
                progress_cb("splitting_audio", target_base_pct, len(all_utterances))

            sub_dir = temp_dir / f"ch_{ch_num}"
            sub_dir.mkdir(parents=True, exist_ok=True)
            chunks, known_dur = split_audio_into_chunks(
                target_path,
                sub_dir,
                safe_limit_bytes=limit_bytes,
            )
            max_duration = max(max_duration, known_dur)
            logger.info(
                "Groq transcription start context=%s channel=%d model=%s size_bytes=%d chunks=%d",
                context_label,
                ch_num,
                model,
                target_path.stat().st_size,
                len(chunks),
            )

            channel_utterances: List[dict] = []
            for c_idx, chunk in enumerate(chunks):
                stage = (
                    "transcribing_client_channel"
                    if len(targets) == 2 and ch_num == 0
                    else "transcribing_mic_channel"
                    if len(targets) == 2 and ch_num == 1
                    else "transcribing_chunk"
                    if len(chunks) > 1
                    else "transcribing_groq"
                )
                pct = min(
                    80,
                    target_base_pct + int(((c_idx) / max(1, len(chunks))) * target_span_pct),
                )
                if progress_cb:
                    progress_cb(stage, pct, len(all_utterances) + len(channel_utterances))

                try:
                    payload = _post_chunk_to_groq(
                        chunk,
                        api_key=api_key,
                        model=model,
                        base_url=base_url,
                        language=language,
                        timeout_seconds=timeout_seconds,
                        max_retries=max_retries,
                        context_label=context_label,
                        http_client=http_client,
                    )
                except GroqTranscriptionError as exc:
                    if len(chunks) > 1:
                        raise GroqTranscriptionError(
                            f"Chunk {c_idx + 1}/{len(chunks)} failed: {exc}"
                        ) from exc
                    raise

                parsed, lang, dur = _parse_groq_segments(
                    payload,
                    channel=ch_num,
                    speaker=speaker,
                    offset_sec=chunk.start_sec,
                )
                if lang and not detected_language:
                    detected_language = lang
                if len(chunks) == 1 and dur > 0:
                    max_duration = max(max_duration, dur)

                ov_start_ms = int(round(chunk.start_sec * 1000))
                ov_end_ms = int(round((chunk.start_sec + chunk.overlap_sec) * 1000))
                channel_utterances = _merge_chunk_utterances(
                    channel_utterances, parsed, ov_start_ms, ov_end_ms
                )
                total_chunks_processed += 1

                done_pct = min(
                    80,
                    target_base_pct + int(((c_idx + 1) / max(1, len(chunks))) * target_span_pct),
                )
                if progress_cb:
                    progress_cb(stage, done_pct, len(all_utterances) + len(channel_utterances))

            all_utterances.extend(channel_utterances)

        if len(targets) > 1 and progress_cb:
            progress_cb("merging_transcript", 81, len(all_utterances))

        all_utterances.sort(key=lambda u: (u["start_ms"], u["channel"]))
        for seq, u in enumerate(all_utterances, start=1):
            u["seq"] = seq

        logger.info(
            "Groq transcription complete context=%s model=%s chunks=%d segments=%d language=%s",
            context_label,
            model,
            total_chunks_processed,
            len(all_utterances),
            detected_language or "unknown",
        )
        return GroqTranscriptionResult(
            utterances=all_utterances,
            detected_language=detected_language,
            duration_seconds=max_duration,
            provider="groq",
            model=model,
            chunks_processed=total_chunks_processed,
        )
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
