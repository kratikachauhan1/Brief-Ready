import os
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.live import ExtensionPairingCode, TranscriptChunk
from app.models.meeting import Meeting
from app.models.source import Source
from app.models.transcript_suggestion import TranscriptSuggestion
from app.schemas.extraction import AnalysisResultSummary
from app.services import live_transcription, transcript_service, workspace_service
from app.services.stt_provider import DeepgramNova3Provider, _resolve_speaker


@pytest.fixture()
def env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "phase_c.db"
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

    monkeypatch.setattr(
        live_transcription,
        "settings",
        replace(
            settings,
            stt_provider="deepgram",
            deepgram_api_key="super-secret-deepgram-test-key",
            deepgram_model="nova-3",
            deepgram_language="multi",
            stt_max_minutes_per_meeting=120,
            stt_estimated_usd_per_minute=0.0077,
        ),
    )
    from app.api.routes import live as live_routes

    monkeypatch.setattr(
        live_routes,
        "settings",
        replace(
            settings,
            stt_provider="deepgram",
            deepgram_api_key="super-secret-deepgram-test-key",
            deepgram_model="nova-3",
            deepgram_language="multi",
            stt_max_minutes_per_meeting=120,
            stt_estimated_usd_per_minute=0.0077,
        ),
    )

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as tc:
        yield tc, TestingSession
    app.dependency_overrides.clear()
    engine.dispose()


def _seed_meeting(tc: TestClient, SessionLocal):
    c = tc.post("/api/clients", json={"name": "Acme Corp"}).json()
    p = tc.post(
        "/api/projects",
        json={"name": "Website Redesign", "project_type": "UI/UX Redesign", "client_id": c["id"]},
    ).json()
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    m = tc.post(
        "/api/meetings",
        json={
            "title": "Design Kickoff",
            "project_id": p["id"],
            "client_id": c["id"],
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=30)).isoformat(),
            "generate_meet_link": False,
        },
    )
    assert m.status_code in (200, 201), m.text
    return c, p, m.json()


def test_transcription_config_hides_api_key(env):
    tc, _ = env
    res = tc.get("/api/transcription/config")
    assert res.status_code == 200
    body = res.json()
    assert body["stt_provider"] == "deepgram"
    assert body["stt_model"] == "nova-3"
    assert body["stt_configured"] is True
    assert body["max_minutes_per_meeting"] == 120
    assert body["estimated_usd_per_minute"] == 0.0077
    assert body["estimated_usd_per_hour"] == round(0.0077 * 60.0, 2)
    assert "super-secret-deepgram-test-key" not in res.text
    assert "api_key" not in res.text.lower()


def test_extension_pairing_auth_and_revocation(env):
    tc, SessionLocal = env
    _, _, meeting = _seed_meeting(tc, SessionLocal)

    # Unauthenticated request rejected
    unauth = tc.get("/api/extension/meetings")
    assert unauth.status_code == 401

    # Generate 6-char pairing code
    code_res = tc.post("/api/extension/pairing-code")
    assert code_res.status_code == 200
    code = code_res.json()["code"]
    assert len(code) == 6

    # Exchange code for token
    pair_res = tc.post("/api/extension/pair", json={"code": code.lower(), "label": "Dev Chrome"})
    assert pair_res.status_code == 200
    paired = pair_res.json()
    token = paired["token"]
    device_id = paired["device_id"]
    assert token.startswith("br_ext_")

    # Code cannot be reused
    reuse_res = tc.post("/api/extension/pair", json={"code": code, "label": "Second Try"})
    assert reuse_res.status_code == 400
    assert "already been used" in reuse_res.json()["detail"].lower()

    # Expired code rejected
    db = SessionLocal()
    user, ws = workspace_service.ensure_default_user_and_workspace(db)
    db.add(
        ExtensionPairingCode(
            workspace_id=ws.id,
            user_id=user.id,
            code="EXP123",
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
    )
    db.commit()
    db.close()
    exp_res = tc.post("/api/extension/pair", json={"code": "EXP123", "label": "Expired"})
    assert exp_res.status_code == 400
    assert "expired" in exp_res.json()["detail"].lower()

    # Token lists workspace meetings
    mtgs_res = tc.get(
        "/api/extension/meetings",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert mtgs_res.status_code == 200
    mtgs = mtgs_res.json()
    assert len(mtgs) == 1
    assert mtgs[0]["id"] == meeting["id"]

    # Device list hides raw token
    devs_res = tc.get("/api/extension/devices")
    assert devs_res.status_code == 200
    assert token not in devs_res.text
    assert any(d["id"] == device_id and d["revoked_at"] is None for d in devs_res.json())

    # Revoke device -> token rejected with 401
    rev_res = tc.delete(f"/api/extension/devices/{device_id}")
    assert rev_res.status_code == 200

    after_rev = tc.get(
        "/api/extension/meetings",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert after_rev.status_code == 401


def test_persist_final_chunk_is_idempotent(env):
    tc, SessionLocal = env
    _, _, m = _seed_meeting(tc, SessionLocal)

    db = SessionLocal()
    meeting = db.get(Meeting, m["id"])
    r1 = live_transcription.persist_final_chunk(
        db,
        meeting=meeting,
        seq=1,
        channel=0,
        speaker="Client",
        text="We need a dark mode toggle.",
        start_ms=1000,
        end_ms=4200,
        confidence=0.98,
        provider="deepgram",
    )
    r2 = live_transcription.persist_final_chunk(
        db,
        meeting=meeting,
        seq=1,
        channel=0,
        speaker="Client",
        text="Duplicate retry text should be ignored.",
        start_ms=1000,
        end_ms=4200,
        confidence=0.95,
        provider="deepgram",
    )
    assert r1.id == r2.id
    assert r2.text == "We need a dark mode toggle."
    assert db.query(TranscriptChunk).filter_by(meeting_id=m["id"]).count() == 1
    db.close()


def test_finalize_meeting_transcript_and_stop_endpoint(env, monkeypatch):
    tc, SessionLocal = env
    _, project, m = _seed_meeting(tc, SessionLocal)

    db = SessionLocal()
    meeting = db.get(Meeting, m["id"])
    meeting.started_at = datetime.now(timezone.utc) - timedelta(seconds=120)
    meeting.transcription_status = "recording"
    db.commit()

    live_transcription.persist_final_chunk(
        db,
        meeting=meeting,
        seq=1,
        channel=0,
        speaker="Client",
        text="Please include mobile responsive layouts for the landing page.",
        start_ms=2000,
        end_ms=7000,
        confidence=0.97,
        provider="deepgram",
    )
    live_transcription.persist_final_chunk(
        db,
        meeting=meeting,
        seq=2,
        channel=1,
        speaker="You (Freelancer)",
        text="Understood, we will deliver desktop and mobile mocks by Friday.",
        start_ms=8000,
        end_ms=13000,
        confidence=0.99,
        provider="deepgram",
    )
    db.close()

    called = {"source_id": None}

    def fake_extract(session, source_id):
        called["source_id"] = source_id
        src = session.get(Source, source_id)
        ws = workspace_service.get_current_workspace(session)
        session.add(
            TranscriptSuggestion(
                workspace_id=ws.id,
                project_id=src.project_id,
                source_id=src.id,
                suggestion_type="requirement",
                title="Mobile responsive landing page",
                description="Ensure landing page supports mobile breakpoints.",
                priority="high",
                exact_quotation="Please include mobile responsive layouts for the landing page.",
                speaker="Client",
                timestamp_label="00:02",
                is_verified=True,
                confidence_score=0.94,
                approval_status="pending",
            )
        )
        session.commit()
        return AnalysisResultSummary(
            status="completed",
            model="gemini-2.5-flash",
            extracted_count=1,
            verified_evidence_count=1,
            unverified_evidence_count=0,
            message="Extracted 1 suggestion.",
        )

    monkeypatch.setattr(transcript_service, "extract_suggestions_for_source", fake_extract)

    stop_res = tc.post(f"/api/meetings/{m['id']}/transcription/stop")
    assert stop_res.status_code == 200, stop_res.text
    state = stop_res.json()
    assert state["transcription_status"] == "completed"
    assert state["meeting_status"] == "completed"
    assert state["source_id"] is not None
    assert called["source_id"] == state["source_id"]
    assert state["duration_seconds"] >= 119
    assert state["estimated_cost_usd"] > 0
    assert len(state["chunks"]) == 2
    assert state["analysis"]["extracted_count"] == 1

    # Verify assembled Source transcript preserves speakers and timestamps
    db = SessionLocal()
    src = db.get(Source, state["source_id"])
    assert src is not None
    assert src.external_ref == f"live-meeting:{m['id']}"
    assert "[00:02] Client: Please include mobile responsive layouts" in src.raw_content
    assert "[00:08] You (Freelancer): Understood, we will deliver" in src.raw_content
    assert db.query(TranscriptSuggestion).filter_by(source_id=src.id, approval_status="pending").count() == 1
    db.close()

    # Activity logged
    acts = tc.get(f"/api/projects/{project['id']}/activity").json()
    assert any(a["entity_type"] == "meeting" and a["action"] == "transcript_finalized" for a in acts)


def test_deepgram_url_and_speaker_resolution():
    async def noop(_):
        pass

    provider = DeepgramNova3Provider(
        api_key="test-key",
        model="nova-3",
        language="multi",
        sample_rate=16000,
        channels=2,
        on_segment=noop,
    )
    url = provider._build_url()
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    assert parsed.scheme == "wss"
    assert parsed.netloc == "api.deepgram.com"
    assert parsed.path == "/v1/listen"
    assert qs["model"] == ["nova-3"]
    assert qs["encoding"] == ["linear16"]
    assert qs["sample_rate"] == ["16000"]
    assert qs["channels"] == ["2"]
    assert qs["multichannel"] == ["true"]
    assert qs["diarize"] == ["true"]
    assert qs["smart_format"] == ["true"]
    assert qs["language"] == ["multi"]

    # Channel 1 is always freelancer microphone
    assert _resolve_speaker(1, [{"speaker": 0}, {"speaker": 2}]) == "You (Freelancer)"
    # Channel 0 uses diarization majority speaker
    assert _resolve_speaker(0, [{"speaker": 0}, {"speaker": 0}, {"speaker": 1}]) == "Client"
    assert _resolve_speaker(0, [{"speaker": 1}, {"speaker": 1}, {"speaker": 0}]) == "Client Speaker 2"
    assert _resolve_speaker(0, []) == "Client"


def test_migration_0004_preserves_pre0004_backup(tmp_path: Path):
    backup = Path(__file__).resolve().parent.parent / "briefready.pre0004.bak"
    if not backup.exists():
        pytest.skip("briefready.pre0004.bak missing")

    copy_db = tmp_path / "m4.db"
    shutil.copy2(backup, copy_db)

    def _snap(p):
        conn = sqlite3.connect(p)
        tbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        d = {t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tbls if t != "alembic_version"}
        conn.close()
        return d

    before = _snap(copy_db)
    env_vars = os.environ.copy()
    env_vars["DATABASE_URL"] = f"sqlite:///{copy_db.as_posix()}"
    res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backup.parent),
        env=env_vars,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    after = _snap(copy_db)
    for tbl, cnt in before.items():
        assert after[tbl] == cnt
    for new_tbl in ("transcript_chunks", "extension_pairing_codes", "extension_tokens"):
        assert new_tbl in after
