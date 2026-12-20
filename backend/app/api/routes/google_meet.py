from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.google_meet import (
    GoogleAuthUrlResponse,
    GoogleCalendarMeetListResponse,
    GoogleMeetImportRequest,
    GoogleMeetImportResponse,
    GoogleMeetListResponse,
    GoogleMeetStatusResponse,
)
from app.services import google_meet_service

router = APIRouter(prefix="/integrations/google-meet", tags=["google-meet"])


@router.get("/status", response_model=GoogleMeetStatusResponse)
def google_meet_status(db: Session = Depends(get_db)) -> GoogleMeetStatusResponse:
    """Return Google OAuth configuration and connection status."""
    return google_meet_service.get_status(db)


@router.get("/auth-url", response_model=GoogleAuthUrlResponse)
def google_meet_auth_url() -> GoogleAuthUrlResponse:
    """Generate a Google OAuth 2.0 consent URL."""
    try:
        return GoogleAuthUrlResponse(auth_url=google_meet_service.create_auth_url())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/callback")
def google_meet_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Handle Google OAuth 2.0 redirect, store tokens server-side, and return to UI."""
    redirect_base = f"{settings.frontend_url}/integrations/google-meet"

    if error:
        qs = urlencode({"oauth_error": error})
        return RedirectResponse(url=f"{redirect_base}?{qs}")

    if not code or not google_meet_service.verify_and_consume_state(state):
        qs = urlencode({"oauth_error": "Invalid or expired OAuth state parameter."})
        return RedirectResponse(url=f"{redirect_base}?{qs}")

    try:
        google_meet_service.exchange_code_for_tokens(db, code=code)
    except Exception as exc:
        qs = urlencode({"oauth_error": str(exc)[:200]})
        return RedirectResponse(url=f"{redirect_base}?{qs}")

    return RedirectResponse(url=f"{redirect_base}?connected=1")


@router.post("/disconnect", response_model=MessageResponse)
def google_meet_disconnect(db: Session = Depends(get_db)) -> MessageResponse:
    """Revoke and remove stored Google OAuth credentials."""
    google_meet_service.disconnect(db)
    return MessageResponse(message="Google Workspace account disconnected.")


@router.get("/meetings", response_model=GoogleMeetListResponse)
def list_google_meetings(db: Session = Depends(get_db)) -> GoogleMeetListResponse:
    """List completed Google Meet conference records and their real transcript availability."""
    try:
        return google_meet_service.list_completed_meetings(db)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.get("/calendar-events", response_model=GoogleCalendarMeetListResponse)
def list_calendar_meet_events(
    db: Session = Depends(get_db),
) -> GoogleCalendarMeetListResponse:
    """List accessible Google Calendar events that contain Google Meet links."""
    try:
        return google_meet_service.list_calendar_meet_events(db)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.post("/import", response_model=GoogleMeetImportResponse)
def import_google_meeting(
    payload: GoogleMeetImportRequest,
    db: Session = Depends(get_db),
) -> GoogleMeetImportResponse:
    """Import a completed Google Meet transcript as a Source and run AI extraction."""
    try:
        return google_meet_service.import_meeting_transcript(
            db=db,
            project_id=payload.project_id,
            conference_record_name=payload.conference_record_name,
            transcript_name=payload.transcript_name,
            title=payload.title,
            analyze=payload.analyze,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except FileExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
