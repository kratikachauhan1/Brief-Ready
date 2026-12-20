from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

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
from app.services import google_meet_service


@pytest.fixture()
def meet_env(tmp_path: Path):
    db_file = tmp_path / "test_meet_cal.db"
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


def test_full_oauth_callback_token_refresh_calendar_and_disconnect(meet_env, monkeypatch):
    SessionLocal, client = meet_env
    monkeypatch.setattr(
        google_meet_service,
        "settings",
        replace(
            settings,
            google_client_id="test-client-id",
            google_client_secret="test-client-secret",
            google_redirect_uri="http://127.0.0.1:8000/api/integrations/google-meet/callback",
            frontend_url="http://127.0.0.1:5173",
        ),
    )

    # 1. Generate OAuth URL and inspect query params
    auth_res = client.get("/api/integrations/google-meet/auth-url")
    assert auth_res.status_code == 200
    auth_url = auth_res.json()["auth_url"]
    parsed = urlparse(auth_url)
    qs = parse_qs(parsed.query)
    assert qs["client_id"] == ["test-client-id"]
    assert qs["redirect_uri"] == [
        "http://127.0.0.1:8000/api/integrations/google-meet/callback"
    ]
    assert "https://www.googleapis.com/auth/calendar.readonly" in qs["scope"][0]
    assert "https://www.googleapis.com/auth/meetings.space.readonly" in qs["scope"][0]
    state = qs["state"][0]

    # 2. Mock token exchange & userinfo on OAuth callback
    def mock_oauth_transport(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == google_meet_service.GOOGLE_TOKEN_URL:
            return httpx.Response(
                200,
                json={
                    "access_token": "initial-access-token",
                    "refresh_token": "persistent-refresh-token",
                    "expires_in": 3600,
                    "token_type": "Bearer",
                    "scope": " ".join(google_meet_service.GOOGLE_MEET_SCOPES),
                },
            )
        if url == google_meet_service.GOOGLE_USERINFO_URL:
            return httpx.Response(
                200,
                json={
                    "email": "kratika@workspace-test.com",
                    "name": "Kratika Chauhan",
                },
            )
        return httpx.Response(404)

    real_exchange = google_meet_service.exchange_code_for_tokens
    monkeypatch.setattr(
        google_meet_service,
        "exchange_code_for_tokens",
        lambda db, code: real_exchange(
            db,
            code=code,
            http_client=httpx.Client(transport=httpx.MockTransport(mock_oauth_transport)),
        ),
    )

    cb_res = client.get(
        "/api/integrations/google-meet/callback",
        params={"code": "auth-code-123", "state": state},
        follow_redirects=False,
    )
    assert cb_res.status_code == 307
    assert cb_res.headers["location"] == "http://127.0.0.1:5173/integrations/google-meet?connected=1"

    # 3. Connection status reflects connected=true without exposing secrets/tokens
    status_res = client.get("/api/integrations/google-meet/status")
    assert status_res.status_code == 200
    st = status_res.json()
    assert st["configured"] is True
    assert st["connected"] is True
    assert st["account_email"] == "kratika@workspace-test.com"
    assert st["account_name"] == "Kratika Chauhan"
    assert "access_token" not in st
    assert "refresh_token" not in st

    # 4. Force token expiration to test automatic refresh + Calendar Meet link extraction
    with SessionLocal() as db:
        tok = db.query(GoogleOAuthToken).first()
        assert tok is not None
        tok.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    def mock_refresh_and_calendar(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == google_meet_service.GOOGLE_TOKEN_URL:
            return httpx.Response(
                200,
                json={"access_token": "refreshed-access-token", "expires_in": 3600},
            )
        if url.startswith(google_meet_service.GOOGLE_CALENDAR_EVENTS_URL):
            assert request.headers["Authorization"] == "Bearer refreshed-access-token"
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "evt-meet-1",
                            "summary": "Client Discovery Call",
                            "status": "confirmed",
                            "start": {"dateTime": "2026-12-20T14:00:00Z"},
                            "end": {"dateTime": "2026-12-20T14:45:00Z"},
                            "hangoutLink": "https://meet.google.com/abc-defg-hij",
                            "organizer": {"email": "kratika@workspace-test.com"},
                            "attendees": [{"displayName": "Client Sponsor"}],
                        },
                        {
                            # Event without Meet link should be excluded
                            "id": "evt-no-meet",
                            "summary": "Lunch Break",
                            "start": {"dateTime": "2026-12-20T12:00:00Z"},
                        },
                    ]
                },
            )
        return httpx.Response(404)

    real_cal = google_meet_service.list_calendar_meet_events
    monkeypatch.setattr(
        google_meet_service,
        "list_calendar_meet_events",
        lambda db: real_cal(
            db,
            http_client=httpx.Client(
                transport=httpx.MockTransport(mock_refresh_and_calendar)
            ),
        ),
    )

    cal_res = client.get("/api/integrations/google-meet/calendar-events")
    assert cal_res.status_code == 200
    events = cal_res.json()["events"]
    assert len(events) == 1
    assert events[0]["summary"] == "Client Discovery Call"
    assert events[0]["meeting_code"] == "abc-defg-hij"
    assert events[0]["meet_link"] == "https://meet.google.com/abc-defg-hij"
    assert events[0]["attendees"] == ["Client Sponsor"]

    # Confirm refreshed token was persisted in SQLite
    with SessionLocal() as db:
        tok = db.query(GoogleOAuthToken).first()
        assert tok is not None
        assert tok.access_token == "refreshed-access-token"

    # 5. Disconnect & verify status returns connected=false
    real_disc = google_meet_service.disconnect
    monkeypatch.setattr(
        google_meet_service,
        "disconnect",
        lambda db: real_disc(
            db,
            http_client=httpx.Client(
                transport=httpx.MockTransport(lambda _r: httpx.Response(200))
            ),
        ),
    )
    disc_res = client.post("/api/integrations/google-meet/disconnect")
    assert disc_res.status_code == 200
    assert client.get("/api/integrations/google-meet/status").json()["connected"] is False
