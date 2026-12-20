import os
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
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
from app.models.oauth_token import GoogleOAuthToken
from app.services import google_meet_service, workspace_service


@pytest.fixture()
def env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "phase_a.db"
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
        google_meet_service,
        "settings",
        replace(
            settings,
            google_client_id="cid",
            google_client_secret="csec",
            google_redirect_uri="http://127.0.0.1:8000/api/integrations/google-meet/callback",
        ),
    )
    app.dependency_overrides[get_db] = _override
    with TestClient(app) as tc:
        yield tc, TestingSession
    app.dependency_overrides.clear()
    engine.dispose()


def _seed_token(SessionLocal, scope: str):
    db = SessionLocal()
    ws = workspace_service.get_current_workspace(db)
    db.add(
        GoogleOAuthToken(
            workspace_id=ws.id,
            provider="google_meet",
            account_email="freelancer@gmail.com",
            account_name="Freelancer",
            access_token="tok-abc",
            refresh_token="ref-xyz",
            scope=scope,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
    )
    db.commit()
    db.close()


def _seed_client_project(tc: TestClient):
    c = tc.post("/api/clients", json={"name": "Aria Client"}).json()
    p = tc.post(
        "/api/projects",
        json={"name": "Landing Revamp", "project_type": "UI/UX Redesign", "client_id": c["id"]},
    ).json()
    return c, p


def test_readonly_scope_flagged_for_reconnect_without_deleting_token(env):
    tc, SessionLocal = env
    _seed_token(SessionLocal, "https://www.googleapis.com/auth/calendar.readonly openid")
    c, p = _seed_client_project(tc)

    st = tc.get("/api/integrations/google-meet/status").json()
    assert st["connected"] is True
    assert st["calendar_write_enabled"] is False
    assert st["needs_reconnect"] is True
    assert "https://www.googleapis.com/auth/calendar.events" in st["missing_scopes"]

    # Token is still preserved!
    db = SessionLocal()
    assert db.query(GoogleOAuthToken).count() == 1
    db.close()

    # Scheduling with Meet link returns clear 403 reconnect guidance
    start = datetime.now(timezone.utc) + timedelta(hours=2)
    r = tc.post(
        "/api/meetings",
        json={
            "title": "Kickoff",
            "project_id": p["id"],
            "client_id": c["id"],
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=30)).isoformat(),
            "generate_meet_link": True,
        },
    )
    assert r.status_code == 403
    assert "calendar.events" in r.json()["detail"]


def test_async_conference_polling_until_ready(env):
    tc, SessionLocal = env
    _seed_token(SessionLocal, "https://www.googleapis.com/auth/calendar.events")
    c, p = _seed_client_project(tc)

    calls = {"post": 0, "get": 0}
    sleeps = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and "calendars/primary/events" in str(request.url):
            calls["post"] += 1
            assert "conferenceDataVersion=1" in str(request.url)
            return httpx.Response(
                200,
                json={
                    "id": "evt_async_1",
                    "htmlLink": "https://calendar.google.com/event?eid=evt_async_1",
                    "conferenceData": {
                        "createRequest": {"status": {"statusCode": "pending"}}
                    },
                },
            )
        if request.method == "GET" and str(request.url).endswith("/evt_async_1"):
            calls["get"] += 1
            if calls["get"] < 2:
                return httpx.Response(
                    200,
                    json={
                        "id": "evt_async_1",
                        "conferenceData": {
                            "createRequest": {"status": {"statusCode": "pending"}}
                        },
                    },
                )
            return httpx.Response(
                200,
                json={
                    "id": "evt_async_1",
                    "htmlLink": "https://calendar.google.com/event?eid=evt_async_1",
                    "hangoutLink": "https://meet.google.com/abc-defg-hij",
                    "conferenceData": {
                        "createRequest": {"status": {"statusCode": "success"}}
                    },
                },
            )
        return httpx.Response(404)

    db = SessionLocal()
    mock_http = httpx.Client(transport=httpx.MockTransport(handler))
    start = datetime.now(timezone.utc) + timedelta(days=1)
    res = google_meet_service.create_calendar_meet_event(
        db,
        title="Async Sync",
        description="Check polling",
        start_time=start,
        end_time=start + timedelta(minutes=45),
        attendees=["aria@example.com"],
        http_client=mock_http,
        sleep_fn=lambda s: sleeps.append(s),
    )
    mock_http.close()
    db.close()

    assert calls["post"] == 1
    assert calls["get"] == 2
    assert len(sleeps) == 2
    assert res["conference_status"] == "ready"
    assert res["meet_link"] == "https://meet.google.com/abc-defg-hij"
    assert res["meeting_code"] == "abc-defg-hij"


def test_pending_conference_refresh_and_crud(env):
    tc, SessionLocal = env
    _seed_token(SessionLocal, "https://www.googleapis.com/auth/calendar.events")
    c, p = _seed_client_project(tc)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "id": "evt_pending_99",
                    "htmlLink": "https://calendar.google.com/event?eid=99",
                    "conferenceData": {
                        "createRequest": {"status": {"statusCode": "pending"}}
                    },
                },
            )
        return httpx.Response(
            200,
            json={
                "id": "evt_pending_99",
                "hangoutLink": "https://meet.google.com/xyz-uvwx-rst",
                "conferenceData": {
                    "createRequest": {"status": {"statusCode": "success"}}
                },
            },
        )

    from app.services import meeting_service
    from app.schemas.meeting import MeetingCreate

    db = SessionLocal()
    mock_http = httpx.Client(transport=httpx.MockTransport(handler))
    # First call: refresh_calendar_meet_link picks up link directly
    start = datetime.now(timezone.utc) + timedelta(hours=3)
    created = meeting_service.schedule_meeting(
        db,
        MeetingCreate(
            title="Design Walkthrough",
            project_id=p["id"],
            client_id=c["id"],
            start_time=start,
            end_time=start + timedelta(minutes=30),
            attendees=["aria@example.com"],
            generate_meet_link=True,
        ),
        http_client=mock_http,
        sleep_fn=lambda _: None,
    )
    mock_http.close()
    db.close()

    assert created.meet_link == "https://meet.google.com/xyz-uvwx-rst"
    assert created.conference_status == "ready"
    assert created.client_name == "Aria Client"
    assert created.project_name == "Landing Revamp"

    # List & filter via HTTP API
    lst = tc.get(f"/api/meetings?client_id={c['id']}&project_id={p['id']}").json()
    assert len(lst) == 1
    assert lst[0]["meeting_code"] == "xyz-uvwx-rst"

    # Activity event recorded
    acts = tc.get(f"/api/projects/{p['id']}/activity").json()
    assert any(a["entity_type"] == "meeting" and a["action"] == "scheduled" for a in acts)

    # Update & delete
    upd = tc.patch(f"/api/meetings/{created.id}", json={"status": "completed"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "completed"

    dl = tc.delete(f"/api/meetings/{created.id}")
    assert dl.status_code == 200


def test_meeting_requires_client_association(env):
    tc, _ = env
    p = tc.post("/api/projects", json={"name": "No Client", "project_type": "Other"}).json()
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    r = tc.post(
        "/api/meetings",
        json={
            "title": "Orphan Meeting",
            "project_id": p["id"],
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=30)).isoformat(),
            "generate_meet_link": False,
        },
    )
    assert r.status_code == 400
    assert "client" in r.json()["detail"].lower()


def test_migration_0003_preserves_pre0003_backup(tmp_path: Path):
    backup = Path(__file__).resolve().parent.parent / "briefready.pre0003.bak"
    if not backup.exists():
        pytest.skip("briefready.pre0003.bak missing")

    copy_db = tmp_path / "m3.db"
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
    assert "meetings" in after
