from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.meeting import Meeting
    from app.models.project import Project
    from app.models.source import Source


class AudioRecording(Base):
    """Uploaded client call/meeting audio recording linked to a project and workspace."""

    __tablename__ = "audio_recordings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    meeting_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False, default="audio/mpeg")
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    channels: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sample_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Processing lifecycle: uploaded | queued | processing | completed | failed
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued", index=True)
    stage: Mapped[str] = mapped_column(String(80), nullable=False, default="queued_for_transcription")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    stt_provider: Mapped[str] = mapped_column(String(40), nullable=False, default="faster-whisper")
    utterance_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    transcript_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    transcript_segments_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    speakers_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gemini_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    project: Mapped["Project"] = relationship()
    client: Mapped[Optional["Client"]] = relationship()
    meeting: Mapped[Optional["Meeting"]] = relationship()
    source: Mapped[Optional["Source"]] = relationship()


class WhatsAppImport(Base):
    """Imported WhatsApp exported .txt conversation linked to a project and workspace."""

    __tablename__ = "whatsapp_imports"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    detected_format: Mapped[str] = mapped_column(String(60), nullable=False, default="android")
    date_order: Mapped[str] = mapped_column(String(16), nullable=False, default="dmy")
    senders_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    system_message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    original_content: Mapped[str] = mapped_column(Text, nullable=False)

    # imported | analyzing | completed | failed
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="imported", index=True)
    analysis_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    project: Mapped["Project"] = relationship()
    client: Mapped[Optional["Client"]] = relationship()
    source: Mapped[Optional["Source"]] = relationship()
    messages: Mapped[List["WhatsAppMessage"]] = relationship(
        back_populates="whatsapp_import",
        cascade="all, delete-orphan",
        order_by="WhatsAppMessage.seq.asc()",
    )


class WhatsAppMessage(Base):
    """Individual parsed message from an imported WhatsApp conversation."""

    __tablename__ = "whatsapp_messages"
    __table_args__ = (
        UniqueConstraint("import_id", "seq", name="uq_whatsapp_messages_import_seq"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    import_id: Mapped[int] = mapped_column(
        ForeignKey("whatsapp_imports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    sender: Mapped[Optional[str]] = mapped_column(String(180), nullable=True, index=True)
    timestamp_raw: Mapped[str] = mapped_column(String(80), nullable=False)
    date_label: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    time_label: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_system_message: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_media_omitted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    whatsapp_import: Mapped["WhatsAppImport"] = relationship(back_populates="messages")


class CommunicationChangeAlert(Base):
    """Detected scope change or conflict across project communication sources requiring approval."""

    __tablename__ = "communication_change_alerts"
    __table_args__ = (
        UniqueConstraint("project_id", "fingerprint", name="uq_change_alerts_project_fingerprint"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # scope_change | conflict
    alert_kind: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    # new_requirement | modified_requirement | removed_requirement | conflicting_instruction
    # deadline_change | deliverable_change | commitment_change
    change_category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")  # low | medium | high

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    impact_assessment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Reference to existing approved/agreed item
    existing_entity_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    existing_entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    existing_statement: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    existing_source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True
    )
    existing_quote: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    existing_speaker: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    existing_date_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    # Reference to new communication evidence
    new_source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    new_suggestion_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("transcript_suggestions.id", ondelete="SET NULL"), nullable=True
    )
    new_statement: Mapped[str] = mapped_column(Text, nullable=False)
    new_quote: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_speaker: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    new_date_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    detection_method: Mapped[str] = mapped_column(
        String(40), nullable=False, default="heuristic"
    )  # gemini | heuristic
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # Human-in-the-loop lifecycle: pending | approved | edited_approved | rejected
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    resolved_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_date_text: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    applied_entity_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    applied_entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    project: Mapped["Project"] = relationship()


class CommunicationAuditLog(Base):
    """Immutable audit trail for approvals, edits, rejections, and conflict resolutions."""

    __tablename__ = "communication_audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True
    )
    alert_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("communication_change_alerts.id", ondelete="SET NULL"), nullable=True
    )
    suggestion_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("transcript_suggestions.id", ondelete="SET NULL"), nullable=True
    )
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    previous_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actor_name: Mapped[str] = mapped_column(String(150), nullable=False, default="Workspace Owner")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
