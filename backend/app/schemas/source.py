from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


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


class SourceResponse(ORMModel):
    id: int
    project_id: int
    title: str
    source_type: str
    participants: Optional[str]
    raw_content: str
    external_ref: Optional[str]
    created_at: datetime
