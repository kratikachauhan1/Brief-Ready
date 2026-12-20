from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

MeetingStatusLiteral = Literal["scheduled", "in_progress", "completed", "cancelled"]


class MeetingCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=250)
    project_id: int = Field(..., ge=1)
    client_id: Optional[int] = Field(default=None, ge=1)
    description: Optional[str] = Field(default=None, max_length=5000)
    start_time: datetime
    end_time: datetime
    timezone: str = Field(default="UTC", max_length=80)
    attendees: List[str] = Field(default_factory=list)
    generate_meet_link: bool = True


class MeetingUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=250)
    description: Optional[str] = Field(default=None, max_length=5000)
    status: Optional[MeetingStatusLiteral] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None


class MeetingResponse(ORMModel):
    id: int
    workspace_id: int
    client_id: Optional[int] = None
    client_name: Optional[str] = None
    project_id: int
    project_name: Optional[str] = None
    source_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    start_time: datetime
    end_time: datetime
    timezone: str
    attendees: List[str] = Field(default_factory=list)
    calendar_event_id: Optional[str] = None
    calendar_html_link: Optional[str] = None
    meet_link: Optional[str] = None
    meeting_code: Optional[str] = None
    conference_status: str
    status: str
    transcription_status: str
    duration_seconds: Optional[int] = None
    created_at: datetime
    updated_at: datetime
