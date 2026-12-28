from __future__ import annotations

import io
import json
import math
import struct
import tempfile
import time
import wave
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.api.routes import live as live_routes
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.live import TranscriptChunk
from app.models.meeting import Meeting
from app.models.source import Source
from app.services import ai_extraction, audio_service, groq_transcription, whisper_service


def _make_mono_wav_bytes(duration_sec: float = 0.6, sample_rate: int = 16000) -> bytes:
    n_frames = int(duration_sec * sample_rate)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        samples = [
            int(10000 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            for i in range(n_frames)
        ]
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue()


def _make_stereo_wav_bytes(
    duration_sec: float = 0.6,
    sample_rate: int = 16000,
    *,
    left_active: bool = True,
    right_active: bool = True,
) -> bytes:
    n_frames = int(duration_sec * sample_rate)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_frames):
            left = int(12000 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate)) if left_active else 0
            right = int(12000 * math.sin(2.0 * math.pi * 660.0 * i / sample_rate)) if right_active else 0
            frames.extend(struct.pack("<hh", left, right))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


@pytest.fixture()
def groq_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "groq_test.db"
    rec_dir = tmp_path / "recordings"
    rec_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    def _override():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    test_settings = replace(
        settings,
        recordings_dir=rec_dir,
        stt_provider="groq",
        groq_api_key="gsk_super_secret_test_key_do_not_leak",
        groq_whisper_model="whisper-large-v3",
        groq_api_base_url="https://api.groq.com/openai/v1",
        groq_language="",
        groq_max_file_mb=20.0,
        groq_chunk_seconds=600,
        groq_chunk_overlap_seconds=2.0,
        groq_max_retries=2,
        local_whisper_enabled=False,
        gemini_api_key="",
    )
    monkeypatch.setattr(groq_transcription, "settings", test_settings)
    monkeypatch.setattr(audio_service, "settings", test_settings)
    monkeypatch.setattr(whisper_service, "settings", test_settings)
    monkeypatch.setattr(live_routes, "settings", test_settings)
    monkeypatch.setattr(ai_extraction, "settings", replace(test_settings, gemini_api_key=""))
    monkeypatch.setattr(audio_service, "SessionLocal", TestingSession)
    monkeypatch.setattr(whisper_service, "SessionLocal", TestingSession)

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as tc:
        yield tc, TestingSession, rec_dir, test_settings, monkeypatch
    app.dependency_overrides.clear()
    engine.dispose()


def _create_project_and_meeting(tc: TestClient):
    c = tc.post("/api/clients", json={"name": "Aarav Mehta", "company_name": "Mehta Studios"}).json()
    p = tc.post(
        "/api/projects",
        json={"name": "Brand Launch Portal", "project_type": "Web Application", "client_id": c["id"]},
    ).json()
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    m = tc.post(
        "/api/meetings",
        json={
            "title": "Hinglish Kickoff Call",
            "project_id": p["id"],
            "client_id": c["id"],
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=30)).isoformat(),
            "generate_meet_link": False,
        },
    ).json()
    code = tc.post("/api/extension/pairing-code").json()["code"]
    pair = tc.post("/api/extension/pair", json={"code": code, "label": "Chrome Test"}).json()
    ext_headers = {"Authorization": f"Bearer {pair['token']}"}
    return c, p, m, ext_headers


def test_config_and_whoami_never_expose_groq_api_key(groq_env):
    tc, _, _, test_settings, _ = groq_env
    _, _, _, ext_headers = _create_project_and_meeting(tc)

    cfg_res = tc.get("/api/transcription/config")
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    assert cfg["stt_provider"] == "groq"
    assert cfg["stt_model"] == "whisper-large-v3"
    assert cfg["stt_configured"] is True
    assert cfg["groq_configured"] is True
    assert cfg["language"] == "auto"
    assert test_settings.groq_api_key not in cfg_res.text
    assert "api_key" not in cfg_res.text.lower()

    whoami_res = tc.get("/api/extension/whoami", headers=ext_headers)
    assert whoami_res.status_code == 200
    who = whoami_res.json()
    assert who["stt_provider"] == "groq"
    assert who["stt_model"] == "whisper-large-v3"
    assert who["groq_configured"] is True
    assert test_settings.groq_api_key not in whoami_res.text


def test_groq_audio_call_hindi_hinglish_and_auto_language(groq_env):
    tc, SessionLocal, _, _, monkeypatch = groq_env
    client, project, _, _ = _create_project_and_meeting(tc)
    captured_requests: List[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = request.content.decode("latin1", errors="ignore")
        captured_requests.append(
            {
                "url": str(request.url),
                "auth": request.headers.get("Authorization"),
                "body": body,
            }
        )
        return httpx.Response(
            200,
            json={
                "language": "hi",
                "duration": 6.4,
                "text": "Haan, homepage ka design Friday tak ready chahiye. हमें mobile view भी चाहिए।",
                "segments": [
                    {"start": 0.0, "end": 3.1, "text": "Haan, homepage ka design Friday tak ready chahiye."},
                    {"start": 3.2, "end": 6.4, "text": "हमें mobile view भी चाहिए।"},
                ],
            },
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    orig_transcribe = groq_transcription.transcribe_audio_file

    def _patched_transcribe(audio_path, **kwargs):
        kwargs["http_client"] = mock_client
        return orig_transcribe(audio_path, **kwargs)

    monkeypatch.setattr(groq_transcription, "transcribe_audio_file", _patched_transcribe)

    wav = _make_mono_wav_bytes(0.5)
    up = tc.post(
        "/api/audio/upload",
        files={"file": ("client_hinglish.wav", wav, "audio/wav")},
        data={"project_id": str(project["id"]), "title": "Discovery Call", "auto_process": "false"},
    )
    assert up.status_code == 201, up.text
    rec_id = up.json()["id"]
    assert up.json()["stt_provider"] == "groq"

    audio_service._run_audio_worker(rec_id, run_gemini=False)
    detail = tc.get(f"/api/audio/{rec_id}").json()
    assert detail["status"] == "completed"
    assert detail["stt_provider"] == "groq"
    assert detail["utterance_count"] == 2
    assert detail["speakers"] == ["Speaker"]  # Mono audio: never invent speaker names
    assert "Friday tak ready chahiye" in detail["transcript_text"]
    assert "हमें mobile view भी चाहिए।" in detail["transcript_text"]
    assert detail["source_id"] is not None

    # Confirm Groq API called correctly without forcing English language
    assert len(captured_requests) == 1
    req = captured_requests[0]
    assert req["url"] == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert req["auth"] == "Bearer gsk_super_secret_test_key_do_not_leak"
    assert 'name="model"' in req["body"] and "whisper-large-v3" in req["body"]
    assert 'name="response_format"' in req["body"] and "verbose_json" in req["body"]
    assert 'name="language"' not in req["body"]

    # Confirm Source linked to right project & client
    db = SessionLocal()
    try:
        src = db.get(Source, detail["source_id"])
        assert src is not None
        assert src.project_id == project["id"]
        assert src.client_id == client["id"]
        assert "हमें mobile view भी चाहिए।" in src.raw_content
    finally:
        db.close()
    mock_client.close()


def test_groq_google_meet_extension_dual_channel_dedupe_and_retry(groq_env, monkeypatch):
    tc, SessionLocal, rec_dir, test_settings, _ = groq_env
    client, project, meeting, ext_headers = _create_project_and_meeting(tc)

    call_count = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        call_count["n"] += 1
        idx = call_count["n"]
        if idx == 1:
            return httpx.Response(
                200,
                json={
                    "language": "en",
                    "duration": 4.0,
                    "segments": [
                        {"start": 0.0, "end": 3.5, "text": "We need Stripe checkout next sprint."}
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "language": "en",
                "duration": 4.0,
                "segments": [
                    {"start": 3.6, "end": 6.0, "text": "Got it, I will scope Stripe checkout today."}
                ],
            },
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    orig_transcribe = groq_transcription.transcribe_audio_file

    def _patched_transcribe(audio_path, **kwargs):
        kwargs["http_client"] = mock_client
        return orig_transcribe(audio_path, **kwargs)

    monkeypatch.setattr(groq_transcription, "transcribe_audio_file", _patched_transcribe)

    # Disable auto-thread briefly? Test upload works even with LOCAL_WHISPER_ENABLED=false!
    monkeypatch.setattr(whisper_service, "start_transcription_job", lambda *_a, **_kw: {"status": "queued", "stage": "queued_for_transcription", "progress": 5})

    stereo_wav = _make_stereo_wav_bytes(0.5, left_active=True, right_active=True)
    up = tc.post(
        f"/api/extension/meetings/{meeting['id']}/upload-recording",
        headers=ext_headers,
        data={"client_upload_id": "meet-rec-101", "duration_seconds": "0.5", "run_gemini": "false"},
        files={"file": ("meet_call.wav", stereo_wav, "audio/wav")},
    )
    assert up.status_code == 200, up.text
    assert up.json()["duplicate"] is False
    assert up.json()["stt_provider"] == "groq"

    # Duplicate upload with SAME client_upload_id prevented
    dup1 = tc.post(
        f"/api/extension/meetings/{meeting['id']}/upload-recording",
        headers=ext_headers,
        data={"client_upload_id": "meet-rec-101", "duration_seconds": "0.5", "run_gemini": "false"},
        files={"file": ("meet_call.wav", stereo_wav, "audio/wav")},
    )
    assert dup1.status_code == 200
    assert dup1.json()["duplicate"] is True

    # Duplicate upload with DIFFERENT client_upload_id but SAME audio bytes prevented
    dup2 = tc.post(
        f"/api/extension/meetings/{meeting['id']}/upload-recording",
        headers=ext_headers,
        data={"client_upload_id": "meet-rec-102-retry", "duration_seconds": "0.5", "run_gemini": "false"},
        files={"file": ("meet_call_copy.wav", stereo_wav, "audio/wav")},
    )
    assert dup2.status_code == 200
    assert dup2.json()["duplicate"] is True

    # Run transcription worker synchronously
    whisper_service._run_transcription_worker(meeting["id"], run_gemini=False)
    st = tc.get(f"/api/extension/meetings/{meeting['id']}/status", headers=ext_headers).json()
    assert st["status"] == "completed"
    assert st["stt_provider"] == "groq"
    assert st["detected_language"] == "en"
    assert st["utterance_count"] == 2
    assert st["source_id"] is not None
    assert call_count["n"] == 2  # Ch0 (Client) + Ch1 (You)

    db = SessionLocal()
    try:
        chunks = list(
            db.scalars(
                select(TranscriptChunk)
                .where(TranscriptChunk.meeting_id == meeting["id"])
                .order_by(TranscriptChunk.seq.asc())
            ).all()
        )
        assert len(chunks) == 2
        assert chunks[0].speaker == "Client"
        assert chunks[0].provider == "groq"
        assert chunks[1].speaker == "You (Freelancer)"
        assert chunks[1].provider == "groq"

        src = db.get(Source, st["source_id"])
        assert src is not None
        assert src.project_id == project["id"]
        assert src.client_id == client["id"]
        assert "[00:00] Client: We need Stripe checkout next sprint." in src.raw_content
        assert "[00:03] You (Freelancer): Got it, I will scope Stripe checkout today." in src.raw_content
    finally:
        db.close()
    mock_client.close()


def test_large_file_exceeding_25mb_splits_chunks_and_cleans_temp(groq_env, tmp_path: Path):
    """Create a real >25 MB uncompressed WAV, verify chunking <20 MB, chronological merge, overlap dedupe, and temp cleanup."""
    _, _, _, test_settings, monkeypatch = groq_env
    # 44.1 kHz stereo 16-bit PCM -> ~176,400 bytes/sec; 150s ≈ 26.46 MB (> 25 MB!).
    large_wav = tmp_path / "long_meeting_over_25mb.wav"
    sr = 44100
    dur_sec = 150
    n_frames = sr * dur_sec
    one_sec = struct.pack("<" + "h" * (sr * 2), *([0] * (sr * 2)))
    # Write gentle tone on first second of each 10s so audio is valid and non-empty
    with wave.open(str(large_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        for _ in range(dur_sec):
            wf.writeframes(one_sec)
    assert large_wav.stat().st_size > 25 * 1024 * 1024

    # Use 60s chunks so 150s produces 3 chronological chunks (~480 KB each, far under 20 MB)
    monkeypatch.setattr(
        groq_transcription,
        "settings",
        replace(test_settings, groq_chunk_seconds=60, groq_chunk_overlap_seconds=2.0),
    )

    uploaded_sizes: List[int] = []
    chunk_responses = [
        {
            "language": "en",
            "duration": 60.0,
            "segments": [
                {"start": 0.0, "end": 5.0, "text": "Part one starts the kickoff meeting."},
                {"start": 57.5, "end": 60.0, "text": "We will launch the new dashboard."},
            ],
        },
        {
            "language": "en",
            "duration": 60.0,
            "segments": [
                {"start": 0.0, "end": 2.5, "text": "We will launch the new dashboard."},  # exact overlap duplicate
                {"start": 2.6, "end": 6.0, "text": "new dashboard by next Tuesday."},  # partial overlap trim
            ],
        },
        {
            "language": "en",
            "duration": 34.0,
            "segments": [
                {"start": 1.0, "end": 4.0, "text": "Final chunk wraps up action items."}
            ],
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        uploaded_sizes.append(len(request.content))
        idx = len(uploaded_sizes) - 1
        return httpx.Response(200, json=chunk_responses[min(idx, len(chunk_responses) - 1)])

    before_temps = set(Path(tempfile.gettempdir()).glob("br_groq_*"))
    with httpx.Client(transport=httpx.MockTransport(handler)) as mock_client:
        res = groq_transcription.transcribe_audio_file(
            large_wav,
            context_label="test:large",
            split_stereo=False,
            http_client=mock_client,
        )
    after_temps = set(Path(tempfile.gettempdir()).glob("br_groq_*"))

    assert res.chunks_processed == 3
    assert len(uploaded_sizes) == 3
    assert all(sz < 20 * 1024 * 1024 for sz in uploaded_sizes)
    assert after_temps == before_temps  # all temp chunk dirs deleted

    texts = [u["text"] for u in res.utterances]
    assert texts[0] == "Part one starts the kickoff meeting."
    assert texts[1] == "We will launch the new dashboard."
    assert texts[2] == "by next Tuesday."  # duplicated "new dashboard" trimmed cleanly
    assert texts[3] == "Final chunk wraps up action items."
    # Chronological timestamps strictly increase across chunks
    assert res.utterances[0]["start_ms"] < res.utterances[1]["start_ms"] < res.utterances[3]["start_ms"]
    assert res.utterances[3]["start_ms"] >= 115000


def test_groq_error_handling_retries_and_missing_key(groq_env, tmp_path: Path, monkeypatch):
    tc, _, _, test_settings, _ = groq_env
    wav_path = tmp_path / "sample.wav"
    wav_path.write_bytes(_make_mono_wav_bytes(0.4))

    # Avoid real sleep delays during unit test retries
    monkeypatch.setattr(groq_transcription.time, "sleep", lambda _s: None)

    # 1. Missing API key fails immediately without network call
    monkeypatch.setattr(groq_transcription, "settings", replace(test_settings, groq_api_key=""))
    with pytest.raises(groq_transcription.GroqConfigError, match="GROQ_API_KEY"):
        groq_transcription.transcribe_audio_file(wav_path)

    # 2. HTTP 401 fails immediately (no retry) and redacts key
    monkeypatch.setattr(groq_transcription, "settings", test_settings)
    auth_calls = {"n": 0}

    def auth_fail(request: httpx.Request) -> httpx.Response:
        auth_calls["n"] += 1
        return httpx.Response(401, json={"error": {"message": f"Invalid key {test_settings.groq_api_key}"}})

    with httpx.Client(transport=httpx.MockTransport(auth_fail)) as c:
        with pytest.raises(groq_transcription.GroqConfigError) as exc_info:
            groq_transcription.transcribe_audio_file(wav_path, http_client=c)
    assert auth_calls["n"] == 1
    assert test_settings.groq_api_key not in str(exc_info.value)

    # 3. HTTP 429 rate limit retries and succeeds
    rl_calls = {"n": 0}

    def rl_then_ok(request: httpx.Request) -> httpx.Response:
        rl_calls["n"] += 1
        if rl_calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "1"}, json={"error": {"message": "Rate limit"}})
        return httpx.Response(200, json={"language": "en", "duration": 1.0, "text": "Recovered after 429."})

    with httpx.Client(transport=httpx.MockTransport(rl_then_ok)) as c:
        ok = groq_transcription.transcribe_audio_file(wav_path, http_client=c)
    assert rl_calls["n"] == 2
    assert ok.utterances[0]["text"] == "Recovered after 429."

    # 4. Persistent HTTP 503 retries max_retries+1 times then raises cleanly
    srv_calls = {"n": 0}

    def srv_fail(request: httpx.Request) -> httpx.Response:
        srv_calls["n"] += 1
        return httpx.Response(503, json={"error": {"message": "Upstream unavailable"}})

    with httpx.Client(transport=httpx.MockTransport(srv_fail)) as c:
        with pytest.raises(groq_transcription.GroqTranscriptionError, match="server error"):
            groq_transcription.transcribe_audio_file(wav_path, http_client=c)
    assert srv_calls["n"] == test_settings.groq_max_retries + 1

    # 5. Network interruption retries then fails cleanly
    net_calls = {"n": 0}

    def net_fail(request: httpx.Request) -> httpx.Response:
        net_calls["n"] += 1
        raise httpx.ConnectError("network down")

    with httpx.Client(transport=httpx.MockTransport(net_fail)) as c:
        with pytest.raises(groq_transcription.GroqTranscriptionError, match="Network error"):
            groq_transcription.transcribe_audio_file(wav_path, http_client=c)
    assert net_calls["n"] == test_settings.groq_max_retries + 1

    # 6. Extension upload rejects unsupported/spoofed files
    _, _, meeting, ext_headers = _create_project_and_meeting(tc)
    bad = tc.post(
        f"/api/extension/meetings/{meeting['id']}/upload-recording",
        headers=ext_headers,
        files={"file": ("evil.exe", b"MZ" + b"0" * 100, "application/octet-stream")},
    )
    assert bad.status_code == 400
    assert "Unsupported audio format" in bad.json()["detail"]

    spoofed = tc.post(
        f"/api/extension/meetings/{meeting['id']}/upload-recording",
        headers=ext_headers,
        files={"file": ("fake.wav", b"<html><script>alert(1)</script></html>" * 5, "audio/wav")},
    )
    assert spoofed.status_code == 400
    assert "does not match a valid" in spoofed.json()["detail"]


def test_partial_chunk_failure_preserves_recording_and_allows_retry(groq_env, monkeypatch):
    tc, _, rec_dir, test_settings, _ = groq_env
    _, project, meeting, ext_headers = _create_project_and_meeting(tc)
    monkeypatch.setattr(groq_transcription.time, "sleep", lambda _s: None)
    monkeypatch.setattr(
        whisper_service,
        "start_transcription_job",
        lambda mid, **_kw: whisper_service.read_job_meta(mid),
    )

    wav = _make_mono_wav_bytes(0.5)
    up = tc.post(
        f"/api/extension/meetings/{meeting['id']}/upload-recording",
        headers=ext_headers,
        data={"client_upload_id": "rec-retry-1", "duration_seconds": "0.5", "run_gemini": "false"},
        files={"file": ("call.wav", wav, "audio/wav")},
    )
    assert up.status_code == 200
    saved_name = up.json()["recording_filename"]
    saved_path = rec_dir / f"meeting_{meeting['id']}" / saved_name
    assert saved_path.exists()

    # First run fails (missing key) -> original recording kept on disk
    monkeypatch.setattr(groq_transcription, "settings", replace(test_settings, groq_api_key=""))
    whisper_service._run_transcription_worker(meeting["id"], run_gemini=False)
    failed = tc.get(f"/api/extension/meetings/{meeting['id']}/status", headers=ext_headers).json()
    assert failed["status"] == "failed"
    assert failed["stage"] == "missing_api_key"
    assert saved_path.exists()  # NEVER deleted on failure

    # Retry after configuring key succeeds without re-recording
    monkeypatch.setattr(groq_transcription, "settings", test_settings)

    def ok_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"language": "en", "duration": 0.5, "text": "Retry succeeded!"})

    with httpx.Client(transport=httpx.MockTransport(ok_handler)) as c:
        orig = groq_transcription.transcribe_audio_file
        monkeypatch.setattr(
            groq_transcription,
            "transcribe_audio_file",
            lambda p, **kw: orig(p, http_client=c, **kw),
        )
        whisper_service._run_transcription_worker(meeting["id"], run_gemini=False)

    done = tc.get(f"/api/extension/meetings/{meeting['id']}/status", headers=ext_headers).json()
    assert done["status"] == "completed"
    assert done["utterance_count"] == 1
    assert done["source_id"] is not None
