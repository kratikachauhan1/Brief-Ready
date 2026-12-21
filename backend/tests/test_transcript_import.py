import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from dataclasses import replace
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
from app.services import ai_extraction


def _make_docx_bytes(paragraphs: list[str]) -> bytes:
    body = "".join(
        f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


@pytest.fixture()
def tc_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "transcript_test.db"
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

    monkeypatch.setattr(ai_extraction, "settings", replace(settings, gemini_api_key=""))
    app.dependency_overrides[get_db] = _override
    with TestClient(app) as tc:
        yield tc, TestingSession, monkeypatch
    app.dependency_overrides.clear()
    engine.dispose()


def _create_client_and_project(tc: TestClient):
    client = tc.post(
        "/api/clients",
        json={"name": "Priya Nair", "company_name": "Studio Sol"},
    ).json()
    project = tc.post(
        "/api/projects",
        json={
            "name": "Portfolio Revamp",
            "project_type": "Web Application",
            "client_id": client["id"],
            "status": "in_progress",
        },
    ).json()
    return client, project


def test_txt_import_and_duplicate_protection(tc_env):
    tc, _, _ = tc_env
    client, project = _create_client_and_project(tc)

    txt = (
        "[00:00:10] Priya: We need a responsive portfolio homepage.\n"
        "[00:01:05] Alex: I will send wireframes by 2026-12-28.\n"
    ).encode("utf-8")

    r1 = tc.post(
        "/api/transcripts/import",
        files={"file": ("kickoff.txt", txt, "text/plain")},
        data={
            "project_id": str(project["id"]),
            "client_id": str(client["id"]),
            "meeting_title": "Kickoff Call",
            "meeting_date": "2026-12-20",
            "meeting_ref": "cal-evt-001",
            "analyze": "false",
        },
    )
    assert r1.status_code == 201, r1.text
    d = r1.json()
    assert d["file_format"] == "txt"
    assert d["file_name"] == "kickoff.txt"
    assert d["client_id"] == client["id"]
    assert d["project_id"] == project["id"]
    assert d["meeting_title"] == "Kickoff Call"
    assert d["meeting_date"] == "2026-12-20"
    assert d["meeting_ref"] == "cal-evt-001"
    assert d["speakers"] == ["Priya", "Alex"]
    assert "responsive portfolio homepage" in d["raw_content"]

    # Duplicate content hash (even with different filename) -> 409
    r_dup = tc.post(
        "/api/transcripts/import",
        files={"file": ("copy.txt", txt, "text/plain")},
        data={"project_id": str(project["id"]), "analyze": "false"},
    )
    assert r_dup.status_code == 409

    # Duplicate meeting_ref with different text -> 409
    r_dup_ref = tc.post(
        "/api/transcripts/import",
        files={"file": ("other.txt", b"Priya: Different text.", "text/plain")},
        data={
            "project_id": str(project["id"]),
            "meeting_ref": "cal-evt-001",
            "analyze": "false",
        },
    )
    assert r_dup_ref.status_code == 409


def test_docx_import_preserves_speakers(tc_env):
    tc, _, _ = tc_env
    client, project = _create_client_and_project(tc)
    docx_bytes = _make_docx_bytes([
        "Priya: Please keep the navigation minimal.",
        "Alex: Agreed, we will use a 4-item header.",
    ])

    resp = tc.post(
        "/api/transcripts/import",
        files={
            "file": (
                "notes.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={
            "project_id": str(project["id"]),
            "client_id": str(client["id"]),
            "meeting_title": "Design Review",
            "analyze": "false",
        },
    )
    assert resp.status_code == 201, resp.text
    d = resp.json()
    assert d["file_format"] == "docx"
    assert d["speakers"] == ["Priya", "Alex"]
    assert "navigation minimal" in d["raw_content"]


def test_rejects_audio_and_unsupported_extensions(tc_env):
    tc, _, _ = tc_env
    _, project = _create_client_and_project(tc)

    for bad_name in ("recording.mp3", "call.wav", "chat.zip"):
        r = tc.post(
            "/api/transcripts/import",
            files={"file": (bad_name, b"fake bytes", "application/octet-stream")},
            data={"project_id": str(project["id"]), "analyze": "false"},
        )
        assert r.status_code == 400
        assert "Only .txt, .docx, and .vtt" in r.json()["detail"]


def test_vtt_import_gemini_extraction_and_approval_workflow(tc_env):
    tc, _, monkeypatch = tc_env
    client, project = _create_client_and_project(tc)

    vtt = """WEBVTT

1
00:00:12.500 --> 00:00:18.000
<v Priya>We need a mobile-friendly gallery page before launch.</v>

2
00:01:05.000 --> 00:01:12.000
<v Alex>I will deliver the Figma prototype by 2026-12-28.</v>

3
00:02:00.000 --> 00:02:06.000
Priya: Should we include a blog section or defer it?
""".encode("utf-8")

    mock_gemini_output = {
        "suggestions": [
            {
                "suggestion_type": "requirement",
                "title": "Mobile-friendly gallery page",
                "description": "Gallery page must work cleanly on mobile before launch.",
                "priority": "high",
                "owner_party": "client",
                "due_date_text": None,
                "exact_quotation": "We need a mobile-friendly gallery page before launch.",
                "speaker": "Priya",
                "timestamp": "00:00:12",
                "confidence_score": 0.94,
                "rationale": "Core requested feature.",
            },
            {
                "suggestion_type": "deliverable",
                "title": "Figma prototype",
                "description": "Deliver interactive Figma prototype for review.",
                "priority": "high",
                "owner_party": "freelancer",
                "due_date_text": "2026-12-28",
                "exact_quotation": "I will deliver the Figma prototype by 2026-12-28.",
                "speaker": "Alex",
                "timestamp": "00:01:05",
                "confidence_score": 0.95,
                "rationale": "Promised deliverable with explicit date.",
            },
            {
                "suggestion_type": "decision",
                "title": "Confirm launch scope",
                "description": "Launch includes mobile gallery first.",
                "priority": "medium",
                "owner_party": "shared",
                "due_date_text": None,
                "exact_quotation": "mobile-friendly gallery page before launch",
                "speaker": "Priya",
                "timestamp": "00:00:12",
                "confidence_score": 0.85,
                "rationale": "Agreed scope priority.",
            },
            {
                "suggestion_type": "action_item",
                "title": "Share prototype review link",
                "description": "Send Figma link to Priya once ready.",
                "priority": "medium",
                "owner_party": "freelancer",
                "due_date_text": "2026-12-28",
                "exact_quotation": "deliver the Figma prototype by 2026-12-28",
                "speaker": "Alex",
                "timestamp": "00:01:05",
                "confidence_score": 0.9,
                "rationale": "Follow-up task.",
            },
            {
                "suggestion_type": "commitment",
                "title": "Deliver prototype by Dec 28",
                "description": "Freelancer committed to delivering Figma prototype by 2026-12-28.",
                "priority": "high",
                "owner_party": "freelancer",
                "due_date_text": "2026-12-28",
                "exact_quotation": "I will deliver the Figma prototype by 2026-12-28.",
                "speaker": "Alex",
                "timestamp": "00:01:05",
                "confidence_score": 0.96,
                "rationale": "Explicit freelancer promise.",
            },
            {
                "suggestion_type": "deadline",
                "title": "Prototype deadline",
                "description": "Explicit deadline stated for prototype delivery.",
                "priority": "high",
                "owner_party": "freelancer",
                "due_date_text": "2026-12-28",
                "exact_quotation": "by 2026-12-28",
                "speaker": "Alex",
                "timestamp": "00:01:05",
                "confidence_score": 0.92,
                "rationale": "Explicit date in transcript.",
            },
            {
                "suggestion_type": "unresolved_question",
                "title": "Blog section scope",
                "description": "Should we include a blog section or defer it?",
                "priority": "medium",
                "owner_party": "client",
                "due_date_text": None,
                "exact_quotation": "Should we include a blog section or defer it?",
                "speaker": "Priya",
                "timestamp": "00:02:00",
                "confidence_score": 0.9,
                "rationale": "Open question requiring client answer.",
            },
        ]
    }

    monkeypatch.setattr(ai_extraction, "settings", replace(settings, gemini_api_key="test-key"))
    monkeypatch.setattr(
        ai_extraction,
        "_call_gemini_raw_json",
        lambda **_kwargs: mock_gemini_output,
    )

    r = tc.post(
        "/api/transcripts/import",
        files={"file": ("call.vtt", vtt, "text/vtt")},
        data={
            "project_id": str(project["id"]),
            "client_id": str(client["id"]),
            "meeting_title": "Scope Call",
            "analyze": "true",
        },
    )
    assert r.status_code == 201, r.text
    detail = r.json()
    assert detail["file_format"] == "vtt"
    assert "[00:00:12] Priya: We need a mobile-friendly gallery page before launch." in detail["raw_content"]
    assert "[00:02:00] Priya: Should we include a blog section or defer it?" in detail["raw_content"]
    assert detail["speakers"] == ["Priya", "Alex"]
    assert detail["analysis"]["status"] == "completed"
    assert len(detail["suggestions"]) == 7
    assert all(s["is_verified"] is True for s in detail["suggestions"])
    assert all(s["approval_status"] == "pending" for s in detail["suggestions"])

    # CRUCIAL: Before user approval, NO tasks/requirements/commitments/questions were created!
    assert tc.get(f"/api/projects/{project['id']}/tasks").json() == []
    assert tc.get(f"/api/projects/{project['id']}").json()["requirements"] == []
    assert tc.get(f"/api/projects/{project['id']}/commitments").json() == []
    assert tc.get(f"/api/projects/{project['id']}/questions").json() == []

    by_type = {s["suggestion_type"]: s for s in detail["suggestions"]}

    # Approve requirement -> creates Requirement with verified EvidenceReference
    ar = tc.post(f"/api/transcripts/suggestions/{by_type['requirement']['id']}/approve")
    assert ar.status_code == 200
    assert ar.json()["created_entity_type"] == "requirement"
    reqs = tc.get(f"/api/projects/{project['id']}").json()["requirements"]
    assert len(reqs) == 1
    assert reqs[0]["approval_status"] == "approved"
    assert reqs[0]["evidence_references"][0]["is_verified"] is True

    # Approve deliverable -> creates Task with parsed ISO due_date
    at = tc.post(f"/api/transcripts/suggestions/{by_type['deliverable']['id']}/approve")
    assert at.status_code == 200
    assert at.json()["created_entity_type"] == "task"
    tasks = tc.get(f"/api/projects/{project['id']}/tasks").json()
    assert len(tasks) == 1
    assert tasks[0]["due_date"] == "2026-12-28"

    # Approve commitment -> creates Commitment
    ac = tc.post(f"/api/transcripts/suggestions/{by_type['commitment']['id']}/approve")
    assert ac.status_code == 200
    assert ac.json()["created_entity_type"] == "commitment"
    assert len(tc.get(f"/api/projects/{project['id']}/commitments").json()) == 1

    # Approve unresolved_question -> creates ClientQuestion
    aq = tc.post(f"/api/transcripts/suggestions/{by_type['unresolved_question']['id']}/approve")
    assert aq.status_code == 200
    assert aq.json()["created_entity_type"] == "question"
    assert len(tc.get(f"/api/projects/{project['id']}/questions").json()) == 1

    # Dismiss action_item -> creates NO additional task
    ad = tc.post(f"/api/transcripts/suggestions/{by_type['action_item']['id']}/dismiss")
    assert ad.status_code == 200
    assert ad.json()["suggestion"]["approval_status"] == "dismissed"
    assert len(tc.get(f"/api/projects/{project['id']}/tasks").json()) == 1

    # Re-running Gemini extraction preserves approved and dismissed suggestions!
    re_ext = tc.post(f"/api/transcripts/{detail['id']}/extract")
    assert re_ext.status_code == 200
    after = tc.get(f"/api/transcripts/{detail['id']}").json()
    assert after["approved_count"] == 4
    assert after["dismissed_count"] == 1


def test_paste_transcript_endpoint_and_duplicate_protection(tc_env):
    tc, _, _ = tc_env
    client, project = _create_client_and_project(tc)

    pasted = (
        "[00:00:05] Priya: We want dark mode on the dashboard.\n"
        "[00:00:40] Alex: I will prototype it by 2026-12-29.\n"
    )
    r = tc.post(
        "/api/transcripts/import-text",
        json={
            "text": pasted,
            "project_id": project["id"],
            "client_id": client["id"],
            "meeting_title": "Extension Call",
            "analyze": False,
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["file_format"] == "pasted"
    assert data["speakers"] == ["Priya", "Alex"]
    assert "dark mode" in data["raw_content"]

    # Duplicate pasted transcript -> 409
    dup = tc.post(
        "/api/transcripts/import-text",
        json={"text": pasted, "project_id": project["id"], "analyze": False},
    )
    assert dup.status_code == 409


def test_migration_0002_preserves_pre0002_backup(tmp_path: Path):
    backup = Path(__file__).resolve().parent.parent / "briefready.pre0002.bak"
    if not backup.exists():
        pytest.skip("briefready.pre0002.bak not found")

    copy_db = tmp_path / "m2.db"
    shutil.copy2(backup, copy_db)

    def _snap(p):
        conn = sqlite3.connect(p)
        tbls = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        d = {t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tbls if t != "alembic_version"}
        conn.close()
        return d

    before = _snap(copy_db)
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{copy_db.as_posix()}"
    res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backup.parent),
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    after = _snap(copy_db)
    for tbl, cnt in before.items():
        assert after[tbl] == cnt
    assert "transcript_suggestions" in after
