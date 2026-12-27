from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.transcript import TranscriptSuggestionResponse


# --- Audio Recordings ---


class AudioSegmentItem(BaseModel):
    seq: int
    speaker: str
    text: str
    start_ms: int
    end_ms: int
    timestamp_label: str


class AudioRecordingSummary(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    project_name: Optional[str] = None
    client_id: Optional[int] = None
    meeting_id: Optional[int] = None
    source_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    original_filename: str
    file_format: str
    content_type: str
    file_size_bytes: int
    channels: Optional[int] = None
    sample_rate: Optional[int] = None
    duration_seconds: Optional[float] = None
    status: str
    stage: str
    progress: int
    error_message: Optional[str] = None
    retry_count: int = 0
    stt_provider: str = "faster-whisper"
    utterance_count: int = 0
    speakers: List[str] = Field(default_factory=list)
    gemini_status: Optional[str] = None
    pending_count: int = 0
    approved_count: int = 0
    dismissed_count: int = 0
    duplicate: bool = False
    audio_stream_url: str = ""
    audio_download_url: str = ""
    processed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AudioRecordingDetail(AudioRecordingSummary):
    transcript_text: Optional[str] = None
    segments: List[AudioSegmentItem] = Field(default_factory=list)
    suggestions: List[TranscriptSuggestionResponse] = Field(default_factory=list)
    alert_count: int = 0


# --- WhatsApp Imports ---


class WhatsAppMessageResponse(ORMModel):
    id: int
    seq: int
    sender: Optional[str] = None
    timestamp_raw: str
    date_label: Optional[str] = None
    time_label: Optional[str] = None
    sent_at: Optional[datetime] = None
    content: str
    is_system_message: bool = False
    is_media_omitted: bool = False
    line_number: int = 1


class WhatsAppPreviewMessage(BaseModel):
    seq: int
    sender: Optional[str] = None
    timestamp_raw: str
    date_label: Optional[str] = None
    time_label: Optional[str] = None
    content: str
    is_system_message: bool = False
    is_media_omitted: bool = False


class WhatsAppPreviewResponse(BaseModel):
    original_filename: str
    detected_format: str
    date_order: str
    senders: List[str] = Field(default_factory=list)
    message_count: int
    system_message_count: int
    first_timestamp: Optional[str] = None
    last_timestamp: Optional[str] = None
    content_hash: str
    is_duplicate_in_project: bool = False
    duplicate_import_id: Optional[int] = None
    duplicate_import_title: Optional[str] = None
    sample_messages: List[WhatsAppPreviewMessage] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class WhatsAppImportSummary(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    project_name: Optional[str] = None
    client_id: Optional[int] = None
    source_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    original_filename: str
    detected_format: str
    date_order: str
    senders: List[str] = Field(default_factory=list)
    message_count: int
    system_message_count: int
    first_message_at: Optional[datetime] = None
    last_message_at: Optional[datetime] = None
    status: str
    analysis_status: Optional[str] = None
    error_message: Optional[str] = None
    pending_count: int = 0
    approved_count: int = 0
    dismissed_count: int = 0
    created_at: datetime
    updated_at: datetime


class WhatsAppImportDetail(WhatsAppImportSummary):
    original_content: str
    messages: List[WhatsAppMessageResponse] = Field(default_factory=list)
    suggestions: List[TranscriptSuggestionResponse] = Field(default_factory=list)
    analysis: Optional[AnalysisResultSummary] = None
    alert_count: int = 0


# --- Scope Change & Conflict Alerts ---


AlertActionLiteral = Literal["approve", "edit_approve", "reject"]


class ChangeAlertResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    alert_kind: str
    change_category: str
    severity: str
    title: str
    summary: str
    reason: str
    impact_assessment: Optional[str] = None
    existing_entity_type: Optional[str] = None
    existing_entity_id: Optional[int] = None
    existing_statement: Optional[str] = None
    existing_source_id: Optional[int] = None
    existing_source_title: Optional[str] = None
    existing_source_type: Optional[str] = None
    existing_quote: Optional[str] = None
    existing_speaker: Optional[str] = None
    existing_date_label: Optional[str] = None
    new_source_id: Optional[int] = None
    new_source_title: Optional[str] = None
    new_source_type: Optional[str] = None
    new_suggestion_id: Optional[int] = None
    new_statement: str
    new_quote: Optional[str] = None
    new_speaker: Optional[str] = None
    new_date_label: Optional[str] = None
    confidence_score: Optional[float] = None
    detection_method: str
    status: str
    resolved_value: Optional[str] = None
    resolved_date_text: Optional[str] = None
    resolution_note: Optional[str] = None
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    applied_entity_type: Optional[str] = None
    applied_entity_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class ChangeAlertDecisionRequest(BaseModel):
    action: AlertActionLiteral
    resolved_value: Optional[str] = Field(default=None, max_length=4000)
    resolved_date_text: Optional[str] = Field(default=None, max_length=80)
    resolution_note: Optional[str] = Field(default=None, max_length=2000)
    actor_name: str = Field(default="Workspace Owner", max_length=150)
    choice: Literal["use_new", "keep_existing", "custom"] = "use_new"


class ChangeDetectionRunResponse(BaseModel):
    project_id: int
    detection_method: str
    alerts_created: int
    alerts_total_pending: int
    message: str
    alerts: List[ChangeAlertResponse] = Field(default_factory=list)


class AuditLogResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    source_id: Optional[int] = None
    alert_id: Optional[int] = None
    suggestion_id: Optional[int] = None
    entity_type: str
    entity_id: Optional[int] = None
    action: str
    previous_value: Optional[str] = None
    new_value: Optional[str] = None
    note: Optional[str] = None
    actor_name: str
    created_at: datetime


# --- Unified Timeline ---


class TimelineLinkedItem(BaseModel):
    id: int
    item_kind: str  # suggestion | requirement | commitment | task | change_alert
    item_type: str
    title: str
    description: Optional[str] = None
    speaker: Optional[str] = None
    timestamp_label: Optional[str] = None
    quote: Optional[str] = None
    approval_status: str
    classification: Optional[str] = None
    due_date_text: Optional[str] = None


class UnifiedTimelineEntry(BaseModel):
    entry_id: str  # e.g. "audio:1", "whatsapp:2", "meeting:3", "source:4"
    entry_kind: str  # meeting | audio_recording | whatsapp_chat | transcript | manual_source
    source_id: Optional[int] = None
    meeting_id: Optional[int] = None
    audio_recording_id: Optional[int] = None
    whatsapp_import_id: Optional[int] = None
    title: str
    subtitle: Optional[str] = None
    event_at: datetime
    speakers: List[str] = Field(default_factory=list)
    status: str
    approval_summary: Dict[str, int] = Field(default_factory=dict)
    raw_content: Optional[str] = None
    audio_stream_url: Optional[str] = None
    audio_download_url: Optional[str] = None
    duration_seconds: Optional[float] = None
    message_count: Optional[int] = None
    meet_link: Optional[str] = None
    whatsapp_messages: List[WhatsAppMessageResponse] = Field(default_factory=list)
    linked_items: List[TimelineLinkedItem] = Field(default_factory=list)


class ProjectIntelligenceOverview(BaseModel):
    project_id: int
    total_communications: int
    audio_count: int
    whatsapp_count: int
    meeting_count: int
    transcript_count: int
    pending_suggestions: int
    pending_scope_changes: int
    pending_conflicts: int
    approved_requirements: int
    extracted_tasks: int
    audit_log_count: int
