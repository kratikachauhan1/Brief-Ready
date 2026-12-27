from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.extraction import AnalysisResultSummary

SuggestionTypeLiteral = Literal[
    "requirement",
    "decision",
    "deliverable",
    "action_item",
    "commitment",
    "client_promise",
    "freelancer_promise",
    "deadline",
    "instruction",
    "scope_change",
    "unresolved_question",
]
OwnerPartyLiteral = Literal["freelancer", "client", "shared", "unspecified"]
ClassificationLiteral = Literal[
    "confirmed_decision",
    "suggestion",
    "discussion",
    "instruction",
    "unspecified",
]


class GeminiSuggestionItem(BaseModel):
    suggestion_type: SuggestionTypeLiteral
    title: str = Field(..., min_length=1, max_length=250)
    description: str = Field(..., min_length=1)
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    owner_party: OwnerPartyLiteral = "unspecified"
    due_date_text: Optional[str] = Field(default=None, max_length=120)
    exact_quotation: Optional[str] = None
    speaker: Optional[str] = Field(default=None, max_length=150)
    timestamp: Optional[str] = Field(default=None, max_length=60)
    source_date_label: Optional[str] = Field(default=None, max_length=80)
    classification: ClassificationLiteral = "unspecified"
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)
    rationale: Optional[str] = None


class GeminiTranscriptExtractionOutput(BaseModel):
    suggestions: List[GeminiSuggestionItem] = Field(default_factory=list)


class TranscriptSuggestionUpdateRequest(BaseModel):
    suggestion_type: Optional[SuggestionTypeLiteral] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=250)
    description: Optional[str] = Field(default=None, min_length=1)
    priority: Optional[Literal["low", "medium", "high", "urgent"]] = None
    owner_party: Optional[OwnerPartyLiteral] = None
    due_date_text: Optional[str] = Field(default=None, max_length=120)
    classification: Optional[ClassificationLiteral] = None
    rationale: Optional[str] = None


class SimilarTaskMatch(BaseModel):
    task_id: int
    title: str
    status: str
    due_date: Optional[date] = None
    similarity: float


class TranscriptSuggestionApproveRequest(BaseModel):
    link_to_existing_task_id: Optional[int] = None
    update_existing_due_date: bool = False
    allow_duplicate: bool = False
    actor_name: str = Field(default="Workspace Owner", max_length=150)


class TranscriptSuggestionResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    source_id: int
    suggestion_type: str
    title: str
    description: str
    priority: str
    owner_party: str
    due_date_text: Optional[str] = None
    exact_quotation: Optional[str] = None
    speaker: Optional[str] = None
    timestamp_label: Optional[str] = None
    source_date_label: Optional[str] = None
    classification: str = "unspecified"
    edited_by_user: bool = False
    linked_task_id: Optional[int] = None
    start_offset: Optional[int] = None
    end_offset: Optional[int] = None
    is_verified: bool = False
    confidence_score: Optional[float] = None
    rationale: Optional[str] = None
    approval_status: str
    applied_entity_type: Optional[str] = None
    applied_entity_id: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class ImportedTranscriptSummary(BaseModel):
    id: int
    project_id: int
    project_name: str
    client_id: Optional[int] = None
    client_name: Optional[str] = None
    title: str
    source_type: str
    meeting_title: Optional[str] = None
    meeting_date: Optional[date] = None
    meeting_ref: Optional[str] = None
    file_name: Optional[str] = None
    file_format: Optional[str] = None
    speakers: List[str] = Field(default_factory=list)
    participants: Optional[str] = None
    pending_count: int = 0
    approved_count: int = 0
    dismissed_count: int = 0
    created_at: datetime


class ImportedTranscriptDetail(ImportedTranscriptSummary):
    raw_content: str
    original_content: Optional[str] = None
    external_ref: Optional[str] = None
    content_hash: Optional[str] = None
    suggestions: List[TranscriptSuggestionResponse] = Field(default_factory=list)
    analysis: Optional[AnalysisResultSummary] = None


class TranscriptTextImportRequest(BaseModel):
    text: str = Field(..., min_length=1)
    project_id: int = Field(..., ge=1)
    client_id: Optional[int] = Field(default=None, ge=1)
    meeting_title: Optional[str] = Field(default=None, max_length=250)
    meeting_date: Optional[date] = None
    meeting_ref: Optional[str] = Field(default=None, max_length=500)
    title: Optional[str] = Field(default=None, max_length=200)
    participants: Optional[str] = Field(default=None, max_length=500)
    analyze: bool = True


class SuggestionActionResponse(BaseModel):
    suggestion: TranscriptSuggestionResponse
    created_entity_type: Optional[str] = None
    created_entity_id: Optional[int] = None
    duplicate_matches: List[SimilarTaskMatch] = Field(default_factory=list)
    message: str
