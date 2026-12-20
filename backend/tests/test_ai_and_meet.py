import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.oauth_token import GoogleOAuthToken
from app.services import ai_extraction, google_meet_service


@pytest.fixture()
def db_and_client(tmp_path: Path):
    db_file = tmp_path / "test_modules.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _set_fk_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=engine, future=True
    )
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield TestingSessionLocal, test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_manual_conversation_without_gemini_key_skips_gracefully(db_and_client, monkeypatch):
    _, client = db_and_client
    monkeypatch.setattr(ai_extraction, "settings", replace(settings, gemini_api_key=""))

    res = client.post(
        "/api/projects",
        json={
            "name": "No Key Project",
            "project_type": "Web Application",
            "initial_conversation": "Client: We need an admin dashboard.",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert len(data["sources"]) == 1
    assert data["latest_analysis"]["status"] == "skipped"
    assert data["requirements"] == []


def test_manual_conversation_gemini_extraction_and_verification(db_and_client, monkeypatch):
    _, client = db_and_client
    monkeypatch.setattr(
        ai_extraction, "settings", replace(settings, gemini_api_key="test-gemini-key")
    )

    sample_conversation = (
        "[00:01:10] Client: We need SSO login with Google.\n"
        "[00:02:05] Client: Do NOT include social media login like Facebook.\n"
        "[00:03:00] Developer: We will deliver a responsive React web portal in 4 weeks.\n"
        "[00:04:15] Client: Actually, let's support CSV export instead of PDF export.\n"
        "[00:05:00] Client: Make the dashboard fast."
    )

    fake_gemini_json = {
        "requirements": [
            {
                "requirement_id": "REQ-001",
                "title": "Google SSO Authentication",
                "description": "Support Single Sign-On using Google.",
                "category": "security",
                "priority": "high",
                "status": "STATED",
                "confidence_score": 0.96,
                "explanation": "Explicitly requested by the client.",
                "actor_type": "client_request",
                "polarity": "requirement",
                "exact_quotation": "We need SSO login with Google.",
                "speaker": "Client",
                "timestamp": "00:01:10",
            },
            {
                "requirement_id": "REQ-002",
                "title": "Exclude Facebook Social Login",
                "description": "Do not implement Facebook or social media login.",
                "category": "scope_exclusion",
                "priority": "medium",
                "status": "STATED",
                "confidence_score": 0.95,
                "explanation": "Explicit client negation/exclusion.",
                "actor_type": "client_request",
                "polarity": "exclusion",
                "exact_quotation": "Do NOT include social media login like Facebook.",
                "speaker": "Client",
                "timestamp": "00:02:05",
            },
            {
                "requirement_id": "REQ-003",
                "title": "Responsive React Portal Timeline Commitment",
                "description": "Deliver a responsive React web portal within 4 weeks.",
                "category": "constraint",
                "priority": "high",
                "status": "STATED",
                "confidence_score": 0.91,
                "explanation": "Commitment made by the developer.",
                "actor_type": "developer_commitment",
                "polarity": "requirement",
                "exact_quotation": "We will deliver a responsive React web portal in 4 weeks.",
                "speaker": "Developer",
                "timestamp": "00:03:00",
            },
            {
                "requirement_id": "REQ-004",
                "title": "CSV Export Supersedes PDF Export",
                "description": "Support CSV export instead of PDF export.",
                "category": "functional",
                "priority": "medium",
                "status": "CONFLICT",
                "confidence_score": 0.88,
                "explanation": "Later correction replaces PDF export with CSV export.",
                "actor_type": "client_request",
                "polarity": "correction",
                "exact_quotation": "Actually, let's support CSV export instead of PDF export.",
                "speaker": "Client",
                "timestamp": "00:04:15",
            },
            {
                "requirement_id": "REQ-005",
                "title": "Dashboard Performance Target",
                "description": "Dashboard should be fast, but no latency SLA was defined.",
                "category": "non_functional",
                "priority": "medium",
                "status": "UNCLEAR",
                "confidence_score": 0.72,
                "explanation": "Subjective term 'fast' lacks measurable criteria.",
                "actor_type": "client_request",
                "polarity": "requirement",
                "exact_quotation": "Make the dashboard fast.",
                "speaker": "Client",
                "timestamp": "00:05:00",
            },
            {
                "requirement_id": "REQ-006",
                "title": "Data Retention & Privacy Policy",
                "description": "Security/privacy retention requirements are absent from the call.",
                "category": "security",
                "priority": "medium",
                "status": "MISSING",
                "confidence_score": 0.85,
                "explanation": "Required by Web Application checklist but not discussed.",
                "actor_type": "unspecified",
                "polarity": "requirement",
                "exact_quotation": None,
                "speaker": None,
                "timestamp": None,
            },
        ]
    }

    def mock_gemini_transport(request: httpx.Request) -> httpx.Response:
        assert "generativelanguage.googleapis.com" in str(request.url)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": json.dumps(fake_gemini_json)}]}}
                ]
            },
        )

    real_analyze = ai_extraction.analyze_source

    def patched_analyze(db, project_id, source_id, http_client=None):
        with httpx.Client(transport=httpx.MockTransport(mock_gemini_transport)) as mock_client:
            return real_analyze(db, project_id, source_id, http_client=mock_client)

    monkeypatch.setattr(ai_extraction, "analyze_source", patched_analyze)

    res = client.post(
        "/api/projects",
        json={
            "name": "Portal Alpha",
            "project_type": "Web Application",
            "initial_conversation": sample_conversation,
        },
    )
    assert res.status_code == 201
    detail = res.json()
    assert detail["latest_analysis"]["status"] == "completed"
    assert detail["latest_analysis"]["extracted_count"] == 6
    assert detail["latest_analysis"]["verified_evidence_count"] == 6
    assert detail["latest_analysis"]["unverified_evidence_count"] == 0

    reqs = {r["code"]: r for r in detail["requirements"]}
    assert reqs["REQ-001"]["status"] == "STATED"
    assert reqs["REQ-001"]["approval_status"] == "pending"
    assert reqs["REQ-001"]["evidence_references"][0]["is_verified"] is True
    assert reqs["REQ-002"]["polarity"] == "exclusion"
    assert reqs["REQ-003"]["actor_type"] == "developer_commitment"
    assert reqs["REQ-004"]["status"] == "CONFLICT"
    assert reqs["REQ-004"]["has_conflict"] is True
    assert reqs["REQ-005"]["status"] == "UNCLEAR"
    assert reqs["REQ-005"]["is_missing_info"] is True
    assert reqs["REQ-006"]["status"] == "MISSING"
    assert reqs["REQ-006"]["is_missing_info"] is True

    # Dashboard stats must match real persisted counts
    stats = client.get("/api/dashboard/stats").json()
    assert stats["requirements_extracted"] == 6
    assert stats["missing_information"] == 2
    assert stats["conflicts_detected"] == 1


def test_google_meet_status_unconfigured(db_and_client, monkeypatch):
    _, client = db_and_client
    monkeypatch.setattr(
        google_meet_service,
        "settings",
        replace(settings, google_client_id="", google_client_secret=""),
    )

    st = client.get("/api/integrations/google-meet/status").json()
    assert st["configured"] is False
    assert st["connected"] is False
    assert "GOOGLE_CLIENT_ID" in st["missing_env_vars"]

    auth = client.get("/api/integrations/google-meet/auth-url")
    assert auth.status_code == 400


def test_google_meet_list_and_import_uses_same_ai_pipeline(db_and_client, monkeypatch):
    SessionLocal, client = db_and_client
    monkeypatch.setattr(
        google_meet_service,
        "settings",
        replace(settings, google_client_id="client-id", google_client_secret="client-secret"),
    )
    monkeypatch.setattr(
        ai_extraction, "settings", replace(settings, gemini_api_key="test-gemini-key")
    )

    # Create a target project first
    proj = client.post(
        "/api/projects",
        json={"name": "Meet Import Project", "project_type": "SaaS Platform"},
    ).json()

    # Seed a valid server-side OAuth token
    with SessionLocal() as db:
        db.add(
            GoogleOAuthToken(
                provider="google_meet",
                account_email="pm@workspace-demo.com",
                account_name="Demo PM",
                access_token="valid-access-token",
                refresh_token="valid-refresh-token",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
        db.commit()

    def mock_meet_transport(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/conferenceRecords?pageSize=25"):
            return httpx.Response(
                200,
                json={
                    "conferenceRecords": [
                        {
                            "name": "conferenceRecords/conf-123",
                            "startTime": "2026-12-19T10:00:00Z",
                            "endTime": "2026-12-19T10:30:00Z",
                            "space": {"name": "spaces/abc", "meetingCode": "abc-defg-hij"},
                        },
                        {
                            # Ongoing meeting (no endTime) should be filtered out
                            "name": "conferenceRecords/conf-live",
                            "startTime": "2026-12-20T18:00:00Z",
                        },
                    ]
                },
            )
        if url.endswith("/conferenceRecords/conf-123/transcripts"):
            return httpx.Response(
                200,
                json={
                    "transcripts": [
                        {
                            "name": "conferenceRecords/conf-123/transcripts/tr-1",
                            "state": "FILE_GENERATED",
                        }
                    ]
                },
            )
        if "/entries" in url:
            return httpx.Response(
                200,
                json={
                    "transcriptEntries": [
                        {
                            "name": "conferenceRecords/conf-123/transcripts/tr-1/entries/1",
                            "participant": "conferenceRecords/conf-123/participants/p1",
                            "text": "We must support multi-tenant workspaces.",
                            "startTime": "2026-12-19T10:05:00Z",
                        }
                    ]
                },
            )
        if url.endswith("/participants/p1"):
            return httpx.Response(
                200,
                json={"signedinUser": {"displayName": "Alex (Client)"}},
            )
        return httpx.Response(404, json={"error": "not found"})

    def mock_gemini_transport(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "requirements": [
                                                {
                                                    "requirement_id": "REQ-001",
                                                    "title": "Multi-tenant Workspaces",
                                                    "description": "Support multi-tenant workspaces.",
                                                    "category": "functional",
                                                    "priority": "high",
                                                    "status": "STATED",
                                                    "confidence_score": 0.94,
                                                    "explanation": "Explicitly stated during Meet call.",
                                                    "actor_type": "client_request",
                                                    "polarity": "requirement",
                                                    "exact_quotation": "We must support multi-tenant workspaces.",
                                                    "speaker": "Alex (Client)",
                                                    "timestamp": "10:05:00 UTC",
                                                }
                                            ]
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            },
        )

    real_list = google_meet_service.list_completed_meetings
    real_import = google_meet_service.import_meeting_transcript
    real_analyze = ai_extraction.analyze_source

    monkeypatch.setattr(
        google_meet_service,
        "list_completed_meetings",
        lambda db: real_list(
            db, http_client=httpx.Client(transport=httpx.MockTransport(mock_meet_transport))
        ),
    )
    monkeypatch.setattr(
        google_meet_service,
        "import_meeting_transcript",
        lambda **kwargs: real_import(
            **kwargs,
            http_client=httpx.Client(transport=httpx.MockTransport(mock_meet_transport)),
        ),
    )
    monkeypatch.setattr(
        ai_extraction,
        "analyze_source",
        lambda db, project_id, source_id: real_analyze(
            db,
            project_id,
            source_id,
            http_client=httpx.Client(transport=httpx.MockTransport(mock_gemini_transport)),
        ),
    )

    # 1. List completed meetings
    meetings_res = client.get("/api/integrations/google-meet/meetings")
    assert meetings_res.status_code == 200
    meetings = meetings_res.json()["meetings"]
    assert len(meetings) == 1
    assert meetings[0]["meeting_code"] == "abc-defg-hij"
    assert meetings[0]["transcript_available"] is True

    # 2. Import transcript & run AI extraction
    imp = client.post(
        "/api/integrations/google-meet/import",
        json={
            "project_id": proj["id"],
            "conference_record_name": meetings[0]["conference_record_name"],
            "transcript_name": meetings[0]["transcript_name"],
        },
    )
    assert imp.status_code == 200
    imp_data = imp.json()
    assert imp_data["entry_count"] == 1
    assert imp_data["source"]["source_type"] == "google_meet"
    assert "[10:05:00 UTC] Alex (Client): We must support multi-tenant workspaces." in imp_data["source"]["raw_content"]
    assert imp_data["analysis"]["status"] == "completed"
    assert imp_data["analysis"]["extracted_count"] == 1

    # 3. Verify project detail has the Meet source and verified requirement
    proj_detail = client.get(f"/api/projects/{proj['id']}").json()
    assert len(proj_detail["sources"]) == 1
    assert len(proj_detail["requirements"]) == 1
    assert proj_detail["requirements"][0]["evidence_references"][0]["is_verified"] is True
    assert proj_detail["requirements"][0]["evidence_references"][0]["speaker"] == "Alex (Client)"
