from __future__ import annotations

import io
import json
import struct
import time
import wave
from dataclasses import replace
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.requirement import Requirement
from app.services import ai_extraction, audio_service, groq_transcription, whatsapp_parser


def _make_wav_bytes(duration_sec: float = 0.5, sample_rate: int = 16000, channels: int = 1) -> bytes:
    buf = io.BytesIO()
    n_frames = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        # Write gentle audible sine-like pattern
        samples = [int(1000 * ((i % 40) - 20) / 20.0) for i in range(n_frames * channels)]
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue()


@pytest.fixture()
def r3_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "round3_test.db"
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

    # Isolate recordings storage and disable live Gemini network calls by default
    monkeypatch.setattr(audio_service, "settings", replace(settings, recordings_dir=rec_dir))
    monkeypatch.setattr(groq_transcription, "settings", replace(settings, groq_api_key="test-key"))
    monkeypatch.setattr(ai_extraction, "settings", replace(settings, gemini_api_key=""))
    app.dependency_overrides[get_db] = _override
    with TestClient(app) as tc:
        yield tc, TestingSession, monkeypatch, rec_dir
    app.dependency_overrides.clear()
    engine.dispose()


def _setup_project(tc: TestClient, *, target_end_date: str | None = "2027-01-15"):
    client = tc.post("/api/clients", json={"name": "Sarah Chen", "company_name": "Northstar"}).json()
    project = tc.post(
        "/api/projects",
        json={
            "name": "Northstar Website",
            "project_type": "Web Application",
            "client_id": client["id"],
            "status": "in_progress",
            "target_end_date": target_end_date,
        },
    ).json()
    return client, project


def _add_approved_requirement(SessionLocal, project_id: int, title: str, description: str):
    db = SessionLocal()
    try:
        req = Requirement(
            project_id=project_id,
            code="REQ-001",
            title=title,
            description=description,
            category="functional",
            priority="high",
            status="STATED",
            approval_status="approved",
            is_missing_info=False,
            has_conflict=False,
        )
        db.add(req)
        db.commit()
        db.refresh(req)
        return req.id
    finally:
        db.close()


# --- COMMITMENT 1: AUDIO UPLOAD & INTELLIGENCE ---


def test_audio_upload_stream_download_and_duplicate(r3_env):
    tc, _, _, _ = r3_env
    _, project = _setup_project(tc)
    wav_bytes = _make_wav_bytes(0.4)

    r1 = tc.post(
        "/api/audio/upload",
        files={"file": ("client_call.wav", wav_bytes, "audio/wav")},
        data={
            "project_id": str(project["id"]),
            "title": "Kickoff Call Audio",
            "description": "Initial discovery call",
            "auto_process": "false",
        },
    )
    assert r1.status_code == 201, r1.text
    rec = r1.json()
    assert rec["title"] == "Kickoff Call Audio"
    assert rec["file_format"] == "wav"
    assert rec["status"] == "uploaded"
    assert rec["duplicate"] is False
    assert rec["duration_seconds"] is not None

    # Stream & download original audio
    rs = tc.get(f"/api/audio/{rec['id']}/stream")
    assert rs.status_code == 200
    assert rs.content == wav_bytes
    rd = tc.get(f"/api/audio/{rec['id']}/download")
    assert rd.status_code == 200
    assert rd.content == wav_bytes

    # Duplicate upload returns existing record cleanly
    r_dup = tc.post(
        "/api/audio/upload",
        files={"file": ("client_call_copy.wav", wav_bytes, "audio/wav")},
        data={"project_id": str(project["id"]), "auto_process": "false"},
    )
    assert r_dup.status_code == 201
    assert r_dup.json()["duplicate"] is True
    assert r_dup.json()["id"] == rec["id"]

    # List recordings for project
    r_list = tc.get(f"/api/audio?project_id={project['id']}")
    assert r_list.status_code == 200
    assert len(r_list.json()) == 1

    # Delete recording removes DB row and disk file
    assert tc.delete(f"/api/audio/{rec['id']}").status_code == 200
    assert tc.get(f"/api/audio/{rec['id']}").status_code == 404


def test_audio_rejects_unsupported_and_spoofed_files(r3_env):
    tc, _, _, _ = r3_env
    _, project = _setup_project(tc)

    bad_ext = tc.post(
        "/api/audio/upload",
        files={"file": ("notes.exe", b"MZ" + b"0" * 100, "application/octet-stream")},
        data={"project_id": str(project["id"]), "auto_process": "false"},
    )
    assert bad_ext.status_code == 400
    assert "Unsupported audio format" in bad_ext.json()["detail"]

    spoofed = tc.post(
        "/api/audio/upload",
        files={"file": ("fake.mp3", b"<html><script>alert(1)</script></html>", "audio/mpeg")},
        data={"project_id": str(project["id"]), "auto_process": "false"},
    )
    assert spoofed.status_code == 400
    assert "does not match a valid" in spoofed.json()["detail"]

    empty = tc.post(
        "/api/audio/upload",
        files={"file": ("empty.wav", b"", "audio/wav")},
        data={"project_id": str(project["id"]), "auto_process": "false"},
    )
    assert empty.status_code == 400


def test_audio_transcription_success_failure_and_retry(r3_env, monkeypatch):
    tc, SessionLocal, _, _ = r3_env
    _, project = _setup_project(tc)
    wav_bytes = _make_wav_bytes(0.4)

    # Mock audio_service SessionLocal so background worker writes into the test DB
    monkeypatch.setattr(audio_service, "SessionLocal", SessionLocal)

    # 1. Simulate Groq transcription failure first
    def _fail_transcribe(*args, **kwargs):
        raise groq_transcription.GroqTranscriptionError("Simulated Groq decoding failure")

    monkeypatch.setattr(groq_transcription, "transcribe_audio_file", _fail_transcribe)
    r = tc.post(
        "/api/audio/upload",
        files={"file": ("call.wav", wav_bytes, "audio/wav")},
        data={"project_id": str(project["id"]), "auto_process": "false"},
    )
    rec_id = r.json()["id"]
    audio_service._run_audio_worker(rec_id, run_gemini=False)
    failed_state = tc.get(f"/api/audio/{rec_id}").json()
    assert failed_state["status"] == "failed"
    assert "Simulated Groq decoding failure" in (failed_state["error_message"] or "")

    # 2. Retry succeeds with timestamped segments
    def _ok_transcribe(*args, **kwargs):
        return groq_transcription.GroqTranscriptionResult(
            utterances=[
                {
                    "seq": 1,
                    "channel": 0,
                    "speaker": "Client",
                    "text": "Let's also add a blog section and 3 additional pages.",
                    "start_ms": 0,
                    "end_ms": 3000,
                    "timestamp_label": "00:00",
                    "provider": "groq",
                },
                {
                    "seq": 2,
                    "channel": 1,
                    "speaker": "You (Freelancer)",
                    "text": "I will send the revised quote by 2027-01-12.",
                    "start_ms": 3200,
                    "end_ms": 6000,
                    "timestamp_label": "00:03",
                    "provider": "groq",
                },
            ],
            detected_language="en",
            duration_seconds=6.0,
            provider="groq",
            model="whisper-large-v3",
            chunks_processed=1,
        )

    monkeypatch.setattr(groq_transcription, "transcribe_audio_file", _ok_transcribe)
    audio_service._run_audio_worker(rec_id, run_gemini=True)
    ok_state = tc.get(f"/api/audio/{rec_id}").json()
    assert ok_state["status"] == "completed"
    assert ok_state["utterance_count"] == 2
    assert len(ok_state["segments"]) == 2
    assert ok_state["segments"][0]["timestamp_label"] == "00:00"
    assert ok_state["source_id"] is not None
    # Heuristic scope-change detection ran automatically and flagged the blog addition!
    assert ok_state["alert_count"] >= 1


# --- COMMITMENT 2: WHATSAPP CHAT PARSER & IMPORT ---


def test_whatsapp_parser_formats_multiline_and_special_chars():
    android = (
        "\ufeff12/01/2026, 10:30\u202fam - Messages and calls are end-to-end encrypted.\n"
        "12/01/2026, 10:31\u202fam - Sarah Chen: We need 5 pages total:\n"
        "Home, About, Services, Pricing, Contact.\n"
        "Can you confirm? 😊\n"
        "13/01/2026, 2:15\u202fpm - Alex: Yes! Sounds good — link: https://example.com\n"
        "13/01/2026, 2:16\u202fpm - Sarah Chen: <Media omitted>\n"
    ).encode("utf-8")
    p_android = whatsapp_parser.parse_whatsapp_chat("android.txt", android)
    assert p_android.detected_format == "android_dash"
    assert p_android.date_order == "dmy"
    assert p_android.senders == ["Sarah Chen", "Alex"]
    assert p_android.system_message_count == 1
    assert p_android.message_count == 4
    assert "Home, About, Services" in p_android.messages[1].content
    assert "😊" in p_android.messages[1].content
    assert p_android.messages[3].is_media_omitted is True

    ios = (
        "[2026-01-20, 14:30:45] Sarah: Let's move delivery to 20 January.\n"
        "[2026-01-20, 14:31:02] Alex: Got it, updating schedule.\n"
    ).encode("utf-8")
    p_ios = whatsapp_parser.parse_whatsapp_chat("ios.txt", ios)
    assert p_ios.detected_format == "ios_bracketed"
    assert p_ios.date_order == "ymd"
    assert p_ios.message_count == 2
    assert p_ios.first_message_at is not None


def test_whatsapp_parser_rejects_invalid_files():
    with pytest.raises(ValueError, match="Unsupported WhatsApp export format"):
        whatsapp_parser.parse_whatsapp_chat("chat.csv", b"a,b,c")
    with pytest.raises(ValueError, match="empty"):
        whatsapp_parser.parse_whatsapp_chat("empty.txt", b"")
    with pytest.raises(ValueError, match="binary"):
        whatsapp_parser.parse_whatsapp_chat("bin.txt", b"\x00\x01\x02\x03binary")
    with pytest.raises(ValueError, match="No valid WhatsApp messages"):
        whatsapp_parser.parse_whatsapp_chat("notes.txt", b"Just random meeting notes without timestamps.")


def test_whatsapp_preview_import_ai_edit_approve_and_dedup(r3_env, monkeypatch):
    tc, SessionLocal, _, _ = r3_env
    _, project = _setup_project(tc, target_end_date="2027-01-15")
    _add_approved_requirement(SessionLocal, project["id"], "5-page website", "Build a website with 5 pages.")

    chat_bytes = (
        "12/01/2027, 10:00 am - Sarah Chen: Maybe we could try dark mode later.\n"
        "14/01/2027, 11:30 am - Sarah Chen: Confirmed: delivery is moved to 2027-01-20.\n"
        "14/01/2027, 11:35 am - Alex: I will send the updated homepage mockup.\n"
    ).encode("utf-8")

    # 1. Preview without persisting
    prev = tc.post(
        "/api/whatsapp/preview",
        files={"file": ("client_wa.txt", chat_bytes, "text/plain")},
        data={"project_id": str(project["id"])},
    )
    assert prev.status_code == 200
    assert prev.json()["message_count"] == 3
    assert prev.json()["is_duplicate_in_project"] is False
    assert tc.get(f"/api/whatsapp?project_id={project['id']}").json() == []

    # 2. Mock Gemini response distinguishing suggestion vs confirmed_decision vs freelancer_promise
    def fake_gemini(*, prompt, api_key, model, http_client=None):
        if "scope-change" in prompt.lower():
            return {"alerts": []}
        return {
            "suggestions": [
                {
                    "suggestion_type": "requirement",
                    "classification": "suggestion",
                    "title": "Optional dark mode",
                    "description": "Client mentioned dark mode as a future idea.",
                    "priority": "low",
                    "owner_party": "client",
                    "exact_quotation": "Maybe we could try dark mode later.",
                    "speaker": "Sarah Chen",
                    "source_date_label": "12/01/2027, 10:00 am",
                    "confidence_score": 0.85,
                },
                {
                    "suggestion_type": "freelancer_promise",
                    "classification": "confirmed_decision",
                    "title": "Send updated homepage mockup",
                    "description": "Alex promised to deliver the updated homepage mockup.",
                    "priority": "high",
                    "owner_party": "freelancer",
                    "exact_quotation": "I will send the updated homepage mockup.",
                    "speaker": "Alex",
                    "source_date_label": "14/01/2027, 11:35 am",
                    "confidence_score": 0.94,
                },
            ]
        }

    monkeypatch.setattr(ai_extraction, "settings", replace(settings, gemini_api_key="test-key"))
    monkeypatch.setattr(ai_extraction, "_call_gemini_raw_json", fake_gemini)

    imp = tc.post(
        "/api/whatsapp/import",
        files={"file": ("client_wa.txt", chat_bytes, "text/plain")},
        data={"project_id": str(project["id"]), "title": "Sarah WA Chat", "analyze": "true"},
    )
    assert imp.status_code == 201, imp.text
    detail = imp.json()
    assert detail["message_count"] == 3
    assert len(detail["suggestions"]) == 2
    assert detail["suggestions"][0]["classification"] == "suggestion"
    assert detail["suggestions"][0]["is_verified"] is True

    # Edit before approve
    sug_id = detail["suggestions"][1]["id"]
    edited = tc.patch(
        f"/api/transcripts/suggestions/{sug_id}",
        json={"title": "Deliver homepage mockup v2", "suggestion_type": "action_item"},
    )
    assert edited.status_code == 200
    assert edited.json()["edited_by_user"] is True

    # Approve creates task with full provenance
    app_res = tc.post(f"/api/transcripts/suggestions/{sug_id}/approve", json={})
    assert app_res.status_code == 200
    assert app_res.json()["created_entity_type"] == "task"

    tasks = tc.get(f"/api/projects/{project['id']}/tasks").json()
    assert len(tasks) == 1
    assert tasks[0]["origin_type"] == "whatsapp_chat"
    assert tasks[0]["origin_speaker"] == "Alex"
    assert "updated homepage mockup" in (tasks[0]["origin_quote"] or "")

    # Reject the suggestion-only item
    rej = tc.post(f"/api/transcripts/suggestions/{detail['suggestions'][0]['id']}/dismiss")
    assert rej.status_code == 200
    assert rej.json()["suggestion"]["approval_status"] == "dismissed"

    # Duplicate import is blocked with 409
    dup = tc.post(
        "/api/whatsapp/import",
        files={"file": ("client_wa_2.txt", chat_bytes, "text/plain")},
        data={"project_id": str(project["id"]), "analyze": "false"},
    )
    assert dup.status_code == 409


# --- COMMITMENT 3: UNIFIED TIMELINE, SCOPE CHANGE, CONFLICTS, AUDIT & DUP TASK PREVENTION ---


def test_unified_timeline_scope_change_conflict_and_audit(r3_env):
    tc, SessionLocal, _, _ = r3_env
    _, project = _setup_project(tc, target_end_date="2027-01-15")
    req_id = _add_approved_requirement(
        SessionLocal,
        project["id"],
        "5-page marketing website",
        "Build a website with 5 pages.",
    )

    # 1. Add meeting transcript proposing scope addition
    tc.post(
        f"/api/projects/{project['id']}/sources",
        json={
            "title": "Mid-project Call",
            "source_type": "meeting_notes",
            "raw_content": "[00:05] Sarah: Let's also add a blog section and 3 additional pages.",
            "analyze": False,
        },
    )
    # 2. Import WhatsApp chat with conflicting delivery deadline
    wa = (
        "14/01/2027, 10:00 am - Sarah: Please confirm final delivery on 2027-01-20.\n"
    ).encode("utf-8")
    tc.post(
        "/api/whatsapp/import",
        files={"file": ("wa.txt", wa, "text/plain")},
        data={"project_id": str(project["id"]), "analyze": "true"},
    )
    # 3. Upload audio recording (no transcription yet)
    tc.post(
        "/api/audio/upload",
        files={"file": ("note.wav", _make_wav_bytes(0.3), "audio/wav")},
        data={"project_id": str(project["id"]), "title": "Voice Memo", "auto_process": "false"},
    )

    # Unified timeline contains all 3 communication sources
    tl = tc.get(f"/api/projects/{project['id']}/timeline").json()
    kinds = {e["entry_kind"] for e in tl}
    assert "audio_recording" in kinds
    assert "whatsapp_chat" in kinds
    assert "manual_source" in kinds

    # Run scope change & conflict detection
    det = tc.post(f"/api/projects/{project['id']}/change-alerts/detect").json()
    assert det["alerts_total_pending"] >= 2
    alert_kinds = {a["alert_kind"] for a in det["alerts"]}
    assert "scope_change" in alert_kinds
    assert "conflict" in alert_kinds

    # Approved target date is NOT modified before human approval!
    assert tc.get(f"/api/projects/{project['id']}").json()["target_end_date"] == "2027-01-15"

    # Approve deadline conflict -> updates project target_end_date AND logs audit trail
    deadline_alert = next(a for a in det["alerts"] if a["change_category"] == "deadline_change")
    dec = tc.post(
        f"/api/projects/{project['id']}/change-alerts/{deadline_alert['id']}/decide",
        json={
            "action": "approve",
            "choice": "use_new",
            "resolution_note": "Client confirmed 20 Jan via WhatsApp.",
            "actor_name": "Alex",
        },
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"
    assert tc.get(f"/api/projects/{project['id']}").json()["target_end_date"] == "2027-01-20"

    # Reject scope change -> approved requirement remains untouched
    scope_alert = next(a for a in det["alerts"] if a["alert_kind"] == "scope_change")
    rej = tc.post(
        f"/api/projects/{project['id']}/change-alerts/{scope_alert['id']}/decide",
        json={"action": "reject", "resolution_note": "Out of phase 1 budget."},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    # Audit trail records both decisions
    logs = tc.get(f"/api/projects/{project['id']}/audit-logs").json()
    actions = {l["action"] for l in logs}
    assert "approved" in actions
    assert "rejected" in actions

    # Intelligence overview reflects accurate counts
    ov = tc.get(f"/api/projects/{project['id']}/intelligence/overview").json()
    assert ov["audio_count"] == 1
    assert ov["whatsapp_count"] == 1
    assert ov["total_communications"] == 3
    assert ov["approved_requirements"] == 1

    # Original requirement untouched
    reqs = tc.get(f"/api/projects/{project['id']}").json()["requirements"]
    assert any(r["id"] == req_id and "5 pages" in r["description"] for r in reqs)


def test_duplicate_task_detection_and_linking(r3_env):
    tc, _, _, _ = r3_env
    _, project = _setup_project(tc)

    existing = tc.post(
        f"/api/projects/{project['id']}/tasks",
        json={"title": "Send homepage wireframes", "due_date": "2027-01-10"},
    ).json()

    sim = tc.get(
        f"/api/projects/{project['id']}/tasks/similar",
        params={"title": "Send updated homepage wireframes", "description": "Share revised wireframes"},
    ).json()
    assert len(sim) >= 1
    assert sim[0]["task_id"] == existing["id"]


def test_split_audio_non_16khz_wav_with_pyav(tmp_path: Path):
    """Ensure non-16kHz WAVs resample and transcode cleanly to MP3 chunks via PyAV for Groq."""
    wav_path = tmp_path / "sample_22050.wav"
    wav_path.write_bytes(_make_wav_bytes(duration_sec=0.5, sample_rate=22050, channels=1))
    out_dir = tmp_path / "chunks"
    out_dir.mkdir()
    chunks, dur = groq_transcription.split_audio_into_chunks(wav_path, out_dir, force_transcode=True)
    assert len(chunks) == 1
    assert chunks[0].path.suffix == ".mp3"
    assert chunks[0].path.exists() and chunks[0].path.stat().st_size > 0
    assert abs(dur - 0.5) < 0.05
