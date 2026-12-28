from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.extraction import AnalysisResultSummary


class TranscriptionConfigResponse(BaseModel):
    mode: str = "post_meeting"
    stt_provider: str = "groq"
    stt_model: str = "whisper-large-v3"
    stt_configured: bool = False
    groq_configured: bool = False
    groq_model: str = "whisper-large-v3"
    groq_max_file_mb: float = 20.0
    faster_whisper_installed: bool = False
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    language: str = "auto"
    gemini_configured: bool = False
    gemini_model: str = "gemini-3.5-flash-lite"
    max_minutes_per_meeting: int = 120
    max_recording_upload_mb: int = 500
    # Kept optional for UI compatibility
    estimated_usd_per_minute: float = 0.0
    estimated_usd_per_hour: float = 0.0


class PairingCodeResponse(BaseModel):
    code: str
    expires_at: datetime


class PairExtensionRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=16)
    label: str = Field(default="Chrome Extension", min_length=1, max_length=120)


class PairExtensionResponse(BaseModel):
    token: str
    device_id: int
    label: str
    workspace_id: int
    workspace_name: Optional[str] = None
    account_email: Optional[str] = None


class ExtensionWhoamiResponse(BaseModel):
    paired: bool = True
    device_id: int
    device_label: str
    workspace_id: int
    workspace_name: str
    workspace_slug: str
    account_email: str
    stt_provider: str = "groq"
    stt_model: str = "whisper-large-v3"
    groq_configured: bool = False
    faster_whisper_installed: bool
    whisper_model: str
    gemini_configured: bool


class ExtensionDeviceSummary(ORMModel):
    id: int
    label: str
    last_used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime


class TranscriptChunkResponse(ORMModel):
    id: int
    meeting_id: int
    seq: int
    channel: int
    speaker: str
    text: str
    start_ms: int
    end_ms: int
    is_final: bool
    confidence: Optional[float] = None
    provider: str
    created_at: datetime


class RecordingUploadResponse(BaseModel):
    meeting_id: int
    status: str
    stage: str
    progress: int
    duplicate: bool = False
    client_upload_id: Optional[str] = None
    recording_filename: Optional[str] = None
    recording_size_bytes: int = 0
    channels: Optional[int] = None
    sample_rate: Optional[int] = None
    duration_seconds: Optional[int] = None
    stt_provider: str = "groq"
    stt_configured: bool = False
    detected_language: Optional[str] = None
    faster_whisper_installed: bool = False
    error: Optional[str] = None
    message: str = ""


class TranscriptionJobStatusResponse(BaseModel):
    meeting_id: int
    status: str  # idle | queued | processing | completed | failed
    stage: str = "waiting"
    progress: int = 0
    error: Optional[str] = None
    recording_filename: Optional[str] = None
    recording_size_bytes: int = 0
    channels: Optional[int] = None
    sample_rate: Optional[int] = None
    duration_seconds: Optional[int] = None
    utterance_count: int = 0
    source_id: Optional[int] = None
    stt_provider: Optional[str] = None
    stt_configured: bool = False
    detected_language: Optional[str] = None
    gemini_status: Optional[str] = None
    faster_whisper_installed: bool = False
    updated_at: Optional[str] = None


class MeetingTranscriptStateResponse(BaseModel):
    meeting_id: int
    transcription_status: str
    meeting_status: str
    stt_provider: Optional[str] = None
    duration_seconds: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    source_id: Optional[int] = None
    chunks: List[TranscriptChunkResponse] = Field(default_factory=list)
    extension_connected: bool = False
    max_minutes_per_meeting: int = 120
    estimated_usd_per_minute: float = 0.0
    faster_whisper_installed: bool = False
    detected_language: Optional[str] = None
    job_status: str = "idle"
    job_stage: str = "waiting"
    job_progress: int = 0
    job_error: Optional[str] = None
    recording_filename: Optional[str] = None
    recording_size_bytes: int = 0
    gemini_status: Optional[str] = None
    analysis: Optional[AnalysisResultSummary] = None
