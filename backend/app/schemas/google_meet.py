from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.extraction import AnalysisResultSummary
from app.schemas.source import SourceResponse


class GoogleMeetStatusResponse(BaseModel):
    configured: bool
    connected: bool
    calendar_write_enabled: bool = False
    needs_reconnect: bool = False
    missing_scopes: List[str] = Field(default_factory=list)
    account_email: Optional[str] = None
    account_name: Optional[str] = None
    missing_env_vars: List[str] = Field(default_factory=list)
    scopes: List[str] = Field(default_factory=list)
    redirect_uri: str


class GoogleAuthUrlResponse(BaseModel):
    auth_url: str


class GoogleMeetRecord(BaseModel):
    conference_record_name: str
    meeting_code: Optional[str] = None
    space_name: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    transcript_available: bool = False
    transcript_state: Optional[str] = None
    transcript_name: Optional[str] = None


class GoogleMeetListResponse(BaseModel):
    meetings: List[GoogleMeetRecord] = Field(default_factory=list)
    account_email: Optional[str] = None


class GoogleCalendarMeetEvent(BaseModel):
    event_id: str
    summary: str
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    meet_link: str
    meeting_code: Optional[str] = None
    organizer_email: Optional[str] = None
    attendees: List[str] = Field(default_factory=list)
    status: Optional[str] = None


class GoogleCalendarMeetListResponse(BaseModel):
    events: List[GoogleCalendarMeetEvent] = Field(default_factory=list)
    account_email: Optional[str] = None


class GoogleMeetImportRequest(BaseModel):
    project_id: int = Field(..., ge=1)
    conference_record_name: str = Field(..., min_length=1)
    transcript_name: str = Field(..., min_length=1)
    title: Optional[str] = Field(default=None, max_length=200)
    analyze: bool = Field(default=True)


class GoogleMeetImportResponse(BaseModel):
    source: SourceResponse
    entry_count: int
    analysis: AnalysisResultSummary
