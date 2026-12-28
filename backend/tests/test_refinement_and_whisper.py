from __future__ import annotations

import io
import math
import struct
import time
import wave
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.oauth_token import GoogleOAuthToken
from app.services import groq_transcription, meeting_audio_service, sample_seed


def _make_stereo_wav_bytes(duration_sec: float = 0.5, sample_rate: int = 16000) -> bytes:
    """Create a real 16-bit 2-channel stereo WAV where Ch 0 has a 440Hz tone and Ch 1 is silent."""
    n_frames = int(duration_sec * sample_rate)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_frames):
            left = int(12000 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            right = 0
            frames.extend(struct.pack("<hh", left, right))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_briefready.db"
    rec_dir = tmp_path / "recordings"
    rec_dir.mkdir(parents=True)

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

    from app.api.routes import live as live_routes

    test_cfg = replace(settings, recordings_dir=rec_dir, groq_api_key="")
    monkeypatch.setattr(meeting_audio_service, "settings", test_cfg)
    monkeypatch.setattr(groq_transcription, "settings", test_cfg)
    monkeypatch.setattr(live_routes, "settings", test_cfg)
    monkeypatch.setattr(meeting_audio_service, "SessionLocal", TestingSession)
    app.dependency_overrides[get_db] = _override
    with TestClient(app) as tc:
        yield tc, TestingSession, rec_dir
    app.dependency_overrides.clear()
    engine.dispose()


def test_sample_seed_on_fresh_install_and_overview(isolated_env):
    tc, SessionLocal, _ = isolated_env
    db = SessionLocal()
    try:
        res1 = sample_seed.seed_if_empty(db)
        assert res1["seeded"] is True
        assert res1["clients_added"] == 3
        assert res1["projects_added"] == 5
        assert res1["meetings_added"] == 4

        # Second call MUST NOT duplicate or overwrite
        res2 = sample_seed.seed_if_empty(db)
        assert res2["seeded"] is False
    finally:
        db.close()

    clients = tc.get("/api/clients").json()
    assert len(clients) == 3
    assert all("[DEMO]" not in c["name"] for c in clients)

    ov = tc.get("/api/dashboard/overview").json()
    assert ov["metrics"]["total_clients"] == 3
    assert ov["metrics"]["total_projects"] == 5
    assert ov["metrics"]["active_projects"] == 5
    assert ov["metrics"]["pending_tasks"] >= 5
    assert ov["metrics"]["pending_approvals"] >= 4
    assert len(ov["upcoming_meetings"]) >= 1
    assert len(ov["recent_activity"]) >= 1


def test_sample_seed_never_overwrites_existing_real_data(isolated_env):
    tc, SessionLocal, _ = isolated_env
    client = tc.post("/api/clients", json={"name": "Existing Real Client"}).json()
    proj = tc.post(
        "/api/projects",
        json={"name": "Existing Real Project", "project_type": "Web App", "client_id": client["id"]},
    ).json()
    db = SessionLocal()
    try:
        db.add(
            GoogleOAuthToken(
                provider="google_meet",
                account_email="dev@company.example",
                access_token="tok",
                scope="https://www.googleapis.com/auth/calendar.events",
            )
        )
        db.commit()
        res = sample_seed.seed_if_empty(db)
        assert res["seeded"] is False
        assert len(list(db.scalars(select(GoogleOAuthToken)).all())) == 1
    finally:
        db.close()

    assert tc.get(f"/api/projects/{proj['id']}").json()["name"] == "Existing Real Project"
    assert len(tc.get("/api/clients").json()) == 1


def test_legacy_local_model_endpoints_removed(isolated_env):
    tc, _, _ = isolated_env
    openapi_paths = set(tc.get("/openapi.json").json().get("paths", {}).keys())
    assert "/api/transcription/model/status" not in openapi_paths
    assert "/api/transcription/model/prepare" not in openapi_paths
    assert tc.get("/api/transcription/model/status").status_code == 404
    assert tc.post("/api/transcription/model/prepare").status_code in {404, 405}


def test_stereo_wav_channel_split(tmp_path: Path):
    src = tmp_path / "stereo.wav"
    src.write_bytes(_make_stereo_wav_bytes(duration_sec=0.3))
    ch0, ch1 = meeting_audio_service.split_stereo_wav_to_mono(src, tmp_path)
    assert ch0.exists() and ch1.exists()
    assert meeting_audio_service.has_audio_energy(ch0) is True
    assert meeting_audio_service.has_audio_energy(ch1) is False


def test_recording_upload_dedupe_and_retry(isolated_env):
    tc, _, _ = isolated_env

    c = tc.post("/api/clients", json={"name": "Upload Client"}).json()
    p = tc.post(
        "/api/projects",
        json={"name": "Upload Project", "project_type": "Web App", "client_id": c["id"]},
    ).json()
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    m = tc.post(
        "/api/meetings",
        json={
            "title": "Upload Call",
            "project_id": p["id"],
            "client_id": c["id"],
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=30)).isoformat(),
            "generate_meet_link": False,
        },
    ).json()

    code = tc.post("/api/extension/pairing-code").json()["code"]
    pair = tc.post("/api/extension/pair", json={"code": code, "label": "Chrome"}).json()
    headers = {"Authorization": f"Bearer {pair['token']}"}

    wav = _make_stereo_wav_bytes(duration_sec=0.4)
    r1 = tc.post(
        f"/api/extension/meetings/{m['id']}/upload-recording",
        headers=headers,
        data={"client_upload_id": "rec-uniq-1", "duration_seconds": "0.4", "run_gemini": "false"},
        files={"file": ("call.wav", wav, "audio/wav")},
    )
    assert r1.status_code == 200
    assert r1.json()["duplicate"] is False
    assert r1.json()["channels"] == 2
    assert r1.json()["sample_rate"] == 16000

    for _ in range(25):
        st = tc.get(f"/api/extension/meetings/{m['id']}/status", headers=headers).json()
        if st["status"] == "failed":
            break
        time.sleep(0.1)
    assert st["status"] == "failed"
    assert "groq_api_key" in (st["error"] or "").lower()

    # Duplicate upload prevention when already completed/queued
    meeting_audio_service.write_job_meta(m["id"], {"status": "completed", "client_upload_id": "rec-uniq-1"})
    r_dup = tc.post(
        f"/api/extension/meetings/{m['id']}/upload-recording",
        headers=headers,
        data={"client_upload_id": "rec-uniq-1", "duration_seconds": "0.4", "run_gemini": "false"},
        files={"file": ("call.wav", wav, "audio/wav")},
    )
    assert r_dup.status_code == 200
    assert r_dup.json()["duplicate"] is True
