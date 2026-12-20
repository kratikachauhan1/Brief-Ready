import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlencode

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.models.oauth_token import GoogleOAuthToken
from app.models.project import Project
from app.models.source import Source
from app.schemas.google_meet import (
    GoogleCalendarMeetEvent,
    GoogleCalendarMeetListResponse,
    GoogleMeetImportResponse,
    GoogleMeetListResponse,
    GoogleMeetRecord,
    GoogleMeetStatusResponse,
)
from app.schemas.source import SourceCreate
from app.services import ai_extraction, project_service, workspace_service

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GOOGLE_CALENDAR_EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
MEET_API_BASE = "https://meet.googleapis.com/v2"

GOOGLE_MEET_SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/meetings.space.readonly",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]

# In-memory CSRF state store (short-lived OAuth handshakes)
_PENDING_STATES: Dict[str, datetime] = {}


def _cleanup_expired_states() -> None:
    now = utc_now()
    expired = [k for k, exp in _PENDING_STATES.items() if exp < now]
    for key in expired:
        _PENDING_STATES.pop(key, None)


def get_missing_google_env_vars() -> List[str]:
    missing: List[str] = []
    if not settings.google_client_id:
        missing.append("GOOGLE_CLIENT_ID")
    if not settings.google_client_secret:
        missing.append("GOOGLE_CLIENT_SECRET")
    if not settings.google_redirect_uri:
        missing.append("GOOGLE_REDIRECT_URI")
    return missing


def is_google_configured() -> bool:
    return len(get_missing_google_env_vars()) == 0


def get_stored_token(
    db: Session, workspace_id: Optional[int] = None
) -> Optional[GoogleOAuthToken]:
    if workspace_id is None:
        ws = workspace_service.get_current_workspace(db)
        workspace_id = ws.id
    token = db.scalar(
        select(GoogleOAuthToken).where(
            GoogleOAuthToken.provider == "google_meet",
            GoogleOAuthToken.workspace_id == workspace_id,
        )
    )
    if token is not None:
        return token
    # Backward compatibility for legacy/test rows created without workspace_id
    return db.scalar(
        select(GoogleOAuthToken).where(
            GoogleOAuthToken.provider == "google_meet",
            GoogleOAuthToken.workspace_id.is_(None),
        )
    )


def get_status(db: Session) -> GoogleMeetStatusResponse:
    missing = get_missing_google_env_vars()
    token = get_stored_token(db)
    return GoogleMeetStatusResponse(
        configured=len(missing) == 0,
        connected=token is not None,
        account_email=token.account_email if token else None,
        account_name=token.account_name if token else None,
        missing_env_vars=missing,
        scopes=GOOGLE_MEET_SCOPES,
        redirect_uri=settings.google_redirect_uri,
    )


def create_auth_url() -> str:
    if not is_google_configured():
        missing = ", ".join(get_missing_google_env_vars())
        raise ValueError(f"Google OAuth is not configured. Missing: {missing}")

    _cleanup_expired_states()
    state = secrets.token_urlsafe(24)
    _PENDING_STATES[state] = utc_now() + timedelta(minutes=10)

    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(GOOGLE_MEET_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def verify_and_consume_state(state: Optional[str]) -> bool:
    _cleanup_expired_states()
    if not state or state not in _PENDING_STATES:
        return False
    exp = _PENDING_STATES.pop(state)
    return exp >= utc_now()


def exchange_code_for_tokens(
    db: Session,
    code: str,
    http_client: Optional[httpx.Client] = None,
) -> GoogleOAuthToken:
    if not is_google_configured():
        missing = ", ".join(get_missing_google_env_vars())
        raise RuntimeError(f"Google OAuth is not configured. Missing: {missing}")

    own_client = http_client is None
    client = http_client or httpx.Client(timeout=30.0)
    try:
        token_resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code >= 400:
            raise RuntimeError(
                f"Google token exchange failed ({token_resp.status_code}): {token_resp.text[:250]}"
            )
        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise RuntimeError("Google token response did not include an access_token.")

        expires_in = int(token_data.get("expires_in", 3600))
        expires_at = utc_now() + timedelta(seconds=expires_in)

        # Fetch connected Workspace user profile
        email: Optional[str] = None
        name: Optional[str] = None
        user_resp = client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code == 200:
            user_data = user_resp.json()
            email = user_data.get("email")
            name = user_data.get("name")
    finally:
        if own_client:
            client.close()

    existing = get_stored_token(db)
    ws = workspace_service.get_current_workspace(db)
    if existing:
        existing.workspace_id = existing.workspace_id or ws.id
        existing.access_token = access_token
        if token_data.get("refresh_token"):
            existing.refresh_token = token_data["refresh_token"]
        existing.token_type = token_data.get("token_type", "Bearer")
        existing.scope = token_data.get("scope", " ".join(GOOGLE_MEET_SCOPES))
        existing.expires_at = expires_at
        existing.account_email = email or existing.account_email
        existing.account_name = name or existing.account_name
        existing.updated_at = utc_now()
        db.commit()
        db.refresh(existing)
        return existing

    record = GoogleOAuthToken(
        workspace_id=ws.id,
        provider="google_meet",
        account_email=email,
        account_name=name,
        access_token=access_token,
        refresh_token=token_data.get("refresh_token"),
        token_type=token_data.get("token_type", "Bearer"),
        scope=token_data.get("scope", " ".join(GOOGLE_MEET_SCOPES)),
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _ensure_valid_access_token(
    db: Session,
    http_client: Optional[httpx.Client] = None,
) -> Tuple[str, GoogleOAuthToken]:
    token = get_stored_token(db)
    if not token:
        raise PermissionError("Google Workspace account is not connected.")

    now = utc_now()
    needs_refresh = False
    if token.expires_at is not None:
        exp = (
            token.expires_at
            if token.expires_at.tzinfo is not None
            else token.expires_at.replace(tzinfo=timezone.utc)
        )
        needs_refresh = exp <= (now + timedelta(seconds=60))

    if not needs_refresh:
        return token.access_token, token

    if not token.refresh_token:
        raise PermissionError(
            "Google access token expired and no refresh token is available. Please reconnect."
        )

    own_client = http_client is None
    client = http_client or httpx.Client(timeout=30.0)
    try:
        resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": token.refresh_token,
                "grant_type": "refresh_token",
            },
        )
        if resp.status_code >= 400:
            raise PermissionError(
                "Unable to refresh Google OAuth token. Please reconnect your Google Workspace account."
            )
        data = resp.json()
        token.access_token = data["access_token"]
        token.expires_at = utc_now() + timedelta(seconds=int(data.get("expires_in", 3600)))
        token.updated_at = utc_now()
        db.commit()
        db.refresh(token)
        return token.access_token, token
    finally:
        if own_client:
            client.close()


def disconnect(db: Session, http_client: Optional[httpx.Client] = None) -> None:
    token = get_stored_token(db)
    if token and token.access_token:
        own_client = http_client is None
        client = http_client or httpx.Client(timeout=15.0)
        try:
            client.post(GOOGLE_REVOKE_URL, params={"token": token.access_token})
        except Exception:
            # Always clear local token even if remote revoke fails.
            pass
        finally:
            if own_client:
                client.close()

    ws = workspace_service.get_current_workspace(db)
    db.execute(
        delete(GoogleOAuthToken).where(
            GoogleOAuthToken.provider == "google_meet",
            (GoogleOAuthToken.workspace_id == ws.id)
            | (GoogleOAuthToken.workspace_id.is_(None)),
        )
    )
    db.commit()


def _parse_iso_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def list_completed_meetings(
    db: Session,
    http_client: Optional[httpx.Client] = None,
) -> GoogleMeetListResponse:
    access_token, token_record = _ensure_valid_access_token(db, http_client=http_client)
    headers = {"Authorization": f"Bearer {access_token}"}

    own_client = http_client is None
    client = http_client or httpx.Client(timeout=30.0)
    try:
        conf_resp = client.get(
            f"{MEET_API_BASE}/conferenceRecords",
            params={"pageSize": 25},
            headers=headers,
        )
        if conf_resp.status_code == 401:
            raise PermissionError("Google OAuth session expired. Please reconnect.")
        if conf_resp.status_code >= 400:
            raise RuntimeError(
                f"Google Meet API error ({conf_resp.status_code}): {conf_resp.text[:300]}"
            )

        records_raw = conf_resp.json().get("conferenceRecords") or []
        meetings: List[GoogleMeetRecord] = []

        for rec in records_raw:
            end_time = _parse_iso_dt(rec.get("endTime"))
            # Only include completed meetings (post-meeting transcript retrieval).
            if end_time is None:
                continue

            rec_name = rec.get("name", "")
            space_info = rec.get("space")
            space_name = (
                space_info.get("name")
                if isinstance(space_info, dict)
                else (space_info if isinstance(space_info, str) else None)
            )
            meeting_code = (
                space_info.get("meetingCode")
                if isinstance(space_info, dict)
                else None
            )

            transcript_available = False
            transcript_state: Optional[str] = None
            transcript_name: Optional[str] = None

            if rec_name:
                tr_resp = client.get(
                    f"{MEET_API_BASE}/{rec_name}/transcripts",
                    headers=headers,
                )
                if tr_resp.status_code == 200:
                    transcripts = tr_resp.json().get("transcripts") or []
                    if transcripts:
                        first_tr = transcripts[0]
                        transcript_name = first_tr.get("name")
                        transcript_state = first_tr.get("state")
                        transcript_available = transcript_state in (
                            "FILE_GENERATED",
                            "ENDED",
                            None,
                        ) and bool(transcript_name)

            meetings.append(
                GoogleMeetRecord(
                    conference_record_name=rec_name,
                    meeting_code=meeting_code,
                    space_name=space_name,
                    start_time=_parse_iso_dt(rec.get("startTime")),
                    end_time=end_time,
                    transcript_available=transcript_available,
                    transcript_state=transcript_state,
                    transcript_name=transcript_name,
                )
            )

        return GoogleMeetListResponse(
            meetings=meetings,
            account_email=token_record.account_email,
        )
    finally:
        if own_client:
            client.close()


def _extract_meet_link_and_code(event: dict) -> Tuple[Optional[str], Optional[str]]:
    meet_link = event.get("hangoutLink")
    if not meet_link:
        conf_data = event.get("conferenceData") or {}
        for ep in conf_data.get("entryPoints") or []:
            uri = ep.get("uri") or ""
            if "meet.google.com" in uri:
                meet_link = uri
                break
    if not meet_link:
        return None, None

    code_part = meet_link.rstrip("/").split("/")[-1].split("?")[0]
    meeting_code = code_part if "-" in code_part else None
    return meet_link, meeting_code


def list_calendar_meet_events(
    db: Session,
    http_client: Optional[httpx.Client] = None,
) -> GoogleCalendarMeetListResponse:
    """Fetch accessible Google Calendar events and extract those with Google Meet links."""
    access_token, token_record = _ensure_valid_access_token(db, http_client=http_client)
    headers = {"Authorization": f"Bearer {access_token}"}

    now = utc_now()
    time_min = (now - timedelta(days=60)).isoformat().replace("+00:00", "Z")
    time_max = (now + timedelta(days=30)).isoformat().replace("+00:00", "Z")

    own_client = http_client is None
    client = http_client or httpx.Client(timeout=30.0)
    try:
        resp = client.get(
            GOOGLE_CALENDAR_EVENTS_URL,
            params={
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": 50,
                "timeMin": time_min,
                "timeMax": time_max,
            },
            headers=headers,
        )
        if resp.status_code == 401:
            raise PermissionError("Google OAuth session expired. Please reconnect.")
        if resp.status_code == 403:
            raise PermissionError(
                "Google Calendar permission is missing or API is disabled. Please reconnect your Google account."
            )
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Google Calendar API error ({resp.status_code}): {resp.text[:300]}"
            )

        items = resp.json().get("items") or []
        events: List[GoogleCalendarMeetEvent] = []
        for item in items:
            meet_link, meeting_code = _extract_meet_link_and_code(item)
            if not meet_link:
                continue

            start_obj = item.get("start") or {}
            end_obj = item.get("end") or {}
            start_raw = start_obj.get("dateTime") or start_obj.get("date")
            end_raw = end_obj.get("dateTime") or end_obj.get("date")

            attendees = [
                a.get("displayName") or a.get("email")
                for a in (item.get("attendees") or [])
                if a.get("displayName") or a.get("email")
            ]

            events.append(
                GoogleCalendarMeetEvent(
                    event_id=item.get("id", ""),
                    summary=item.get("summary") or "Untitled Meeting",
                    start_time=_parse_iso_dt(start_raw),
                    end_time=_parse_iso_dt(end_raw),
                    meet_link=meet_link,
                    meeting_code=meeting_code,
                    organizer_email=(item.get("organizer") or {}).get("email"),
                    attendees=attendees,
                    status=item.get("status"),
                )
            )

        return GoogleCalendarMeetListResponse(
            events=events,
            account_email=token_record.account_email,
        )
    finally:
        if own_client:
            client.close()


def _resolve_participant_name(
    participant_resource: Optional[str],
    cache: Dict[str, str],
    client: httpx.Client,
    headers: Dict[str, str],
) -> str:
    if not participant_resource:
        return "Unknown Speaker"
    if participant_resource in cache:
        return cache[participant_resource]

    speaker_name = "Participant"
    try:
        resp = client.get(f"{MEET_API_BASE}/{participant_resource}", headers=headers)
        if resp.status_code == 200:
            pdata = resp.json()
            if isinstance(pdata.get("signedinUser"), dict):
                speaker_name = (
                    pdata["signedinUser"].get("displayName")
                    or pdata["signedinUser"].get("user")
                    or "Signed-in User"
                )
            elif isinstance(pdata.get("anonymousUser"), dict):
                speaker_name = (
                    pdata["anonymousUser"].get("displayName") or "Guest"
                )
            elif isinstance(pdata.get("phoneUser"), dict):
                speaker_name = pdata["phoneUser"].get("displayName") or "Phone Caller"
    except Exception:
        pass

    cache[participant_resource] = speaker_name
    return speaker_name


def _format_timestamp_label(iso_ts: Optional[str]) -> str:
    dt = _parse_iso_dt(iso_ts)
    if not dt:
        return "--:--:--"
    return dt.astimezone(timezone.utc).strftime("%H:%M:%S UTC")


def import_meeting_transcript(
    db: Session,
    project_id: int,
    conference_record_name: str,
    transcript_name: str,
    title: Optional[str] = None,
    analyze: bool = True,
    http_client: Optional[httpx.Client] = None,
) -> GoogleMeetImportResponse:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    clean_ref = conference_record_name.strip()
    existing_source = db.scalar(
        select(Source).where(
            Source.project_id == project_id,
            Source.external_ref == clean_ref,
        )
    )
    if existing_source is not None:
        raise FileExistsError(
            f"This Google Meet transcript ({clean_ref}) has already been imported into project '{project.name}'."
        )

    access_token, _ = _ensure_valid_access_token(db, http_client=http_client)
    headers = {"Authorization": f"Bearer {access_token}"}

    own_client = http_client is None
    client = http_client or httpx.Client(timeout=30.0)
    try:
        entries: List[dict] = []
        page_token: Optional[str] = None
        while True:
            params: Dict[str, object] = {"pageSize": 100}
            if page_token:
                params["pageToken"] = page_token
            resp = client.get(
                f"{MEET_API_BASE}/{transcript_name}/entries",
                params=params,
                headers=headers,
            )
            if resp.status_code == 404:
                raise FileNotFoundError("Transcript entries were not found for this meeting.")
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"Google Meet transcript fetch failed ({resp.status_code}): {resp.text[:300]}"
                )
            payload = resp.json()
            entries.extend(payload.get("transcriptEntries") or [])
            page_token = payload.get("nextPageToken")
            if not page_token:
                break

        if not entries:
            raise FileNotFoundError(
                "This meeting transcript exists but has no recorded speech entries yet."
            )

        speaker_cache: Dict[str, str] = {}
        formatted_lines: List[str] = []
        participants_seen: List[str] = []

        for entry in entries:
            text = (entry.get("text") or "").strip()
            if not text:
                continue
            speaker = _resolve_participant_name(
                entry.get("participant"),
                cache=speaker_cache,
                client=client,
                headers=headers,
            )
            if speaker not in participants_seen:
                participants_seen.append(speaker)
            ts_label = _format_timestamp_label(entry.get("startTime"))
            formatted_lines.append(f"[{ts_label}] {speaker}: {text}")

        if not formatted_lines:
            raise FileNotFoundError("Transcript entries contained no usable text.")

        raw_transcript = "\n".join(formatted_lines)
        source_title = (
            title.strip()
            if title and title.strip()
            else f"Google Meet Transcript ({conference_record_name.split('/')[-1]})"
        )

        # Save as a Source and pass through the exact same AI extraction pipeline
        saved = project_service.add_source_to_project(
            db=db,
            project_id=project_id,
            payload=SourceCreate(
                title=source_title,
                source_type="google_meet",
                participants=", ".join(participants_seen) if participants_seen else None,
                raw_content=raw_transcript,
                external_ref=conference_record_name,
                analyze=False,
            ),
        )
        assert saved is not None
        source_response, _ = saved

        if analyze:
            analysis = ai_extraction.analyze_source(
                db=db,
                project_id=project_id,
                source_id=source_response.id,
            )
        else:
            analysis = ai_extraction.AnalysisResultSummary(
                status="skipped",
                extracted_count=0,
                message="AI extraction skipped by request.",
            )
        source_response.analysis = analysis

        return GoogleMeetImportResponse(
            source=source_response,
            entry_count=len(formatted_lines),
            analysis=analysis,
        )
    finally:
        if own_client:
            client.close()
