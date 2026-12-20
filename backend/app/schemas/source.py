from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.extraction import AnalysisResultSummary


class SourceCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Short title for the conversation source")
    source_type: str = Field(
        default="manual_conversation",
        max_length=50,
        description="Origin type such as manual_conversation, meeting_notes, email_thread, or google_meet",
    )
    participants: Optional[str] = Field(default=None, max_length=500)
    raw_content: str = Field(..., min_length=1, description="Full pasted client conversation or notes")
    external_ref: Optional[str] = Field(default=None, max_length=500)
    analyze: bool = Field(
        default=True,
        description="Run AI requirement extraction automatically after saving the source",
    )


class SourceResponse(ORMModel):
    id: int
    project_id: int
    client_id: Optional[int] = None
    title: str
    source_type: str
    participants: Optional[str]
    raw_content: str
    external_ref: Optional[str]
    meeting_title: Optional[str] = None
    meeting_date: Optional[date] = None
    meeting_ref: Optional[str] = None
    file_name: Optional[str] = None
    file_format: Optional[str] = None
    created_at: datetime
    analysis: Optional[AnalysisResultSummary] = None
