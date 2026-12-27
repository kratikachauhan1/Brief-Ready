"""Round 3: Audio recordings, WhatsApp imports, scope change/conflict alerts, audit logs

Revision ID: 0005_round3_comm_intel
Revises: 0004_live_transcription
Create Date: 2026-12-27 22:35:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_round3_comm_intel"
down_revision: Union[str, None] = "0004_live_transcription"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    # Additive columns on existing tables
    if "transcript_suggestions" in tables:
        cols = {c["name"] for c in inspector.get_columns("transcript_suggestions")}
        if "classification" not in cols:
            op.add_column(
                "transcript_suggestions",
                sa.Column("classification", sa.String(40), nullable=False, server_default="unspecified"),
            )
        if "source_date_label" not in cols:
            op.add_column(
                "transcript_suggestions",
                sa.Column("source_date_label", sa.String(80), nullable=True),
            )
        if "edited_by_user" not in cols:
            op.add_column(
                "transcript_suggestions",
                sa.Column("edited_by_user", sa.Boolean(), nullable=False, server_default=sa.false()),
            )
        if "linked_task_id" not in cols:
            op.add_column(
                "transcript_suggestions",
                sa.Column("linked_task_id", sa.Integer(), nullable=True),
            )

    if "tasks" in tables:
        cols = {c["name"] for c in inspector.get_columns("tasks")}
        for col_name, col_type in [
            ("origin_type", sa.String(50)),
            ("origin_quote", sa.Text()),
            ("origin_speaker", sa.String(150)),
            ("origin_timestamp", sa.String(80)),
            ("why_created", sa.Text()),
        ]:
            if col_name not in cols:
                op.add_column("tasks", sa.Column(col_name, col_type, nullable=True))

    if "audio_recordings" not in tables:
        op.create_table(
            "audio_recordings",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="SET NULL"), nullable=True),
            sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(250), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("original_filename", sa.String(255), nullable=False),
            sa.Column("stored_filename", sa.String(255), nullable=False, unique=True),
            sa.Column("file_format", sa.String(20), nullable=False),
            sa.Column("content_type", sa.String(120), nullable=False, server_default="audio/mpeg"),
            sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("content_hash", sa.String(64), nullable=False),
            sa.Column("channels", sa.Integer(), nullable=True),
            sa.Column("sample_rate", sa.Integer(), nullable=True),
            sa.Column("duration_seconds", sa.Float(), nullable=True),
            sa.Column("status", sa.String(40), nullable=False, server_default="queued"),
            sa.Column("stage", sa.String(80), nullable=False, server_default="queued_for_transcription"),
            sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("stt_provider", sa.String(40), nullable=False, server_default="faster-whisper"),
            sa.Column("utterance_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("transcript_text", sa.Text(), nullable=True),
            sa.Column("transcript_segments_json", sa.Text(), nullable=True),
            sa.Column("speakers_json", sa.Text(), nullable=True),
            sa.Column("gemini_status", sa.String(40), nullable=True),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_audio_recordings_workspace_id", "audio_recordings", ["workspace_id"])
        op.create_index("ix_audio_recordings_project_id", "audio_recordings", ["project_id"])
        op.create_index("ix_audio_recordings_content_hash", "audio_recordings", ["content_hash"])
        op.create_index("ix_audio_recordings_status", "audio_recordings", ["status"])

    if "whatsapp_imports" not in tables:
        op.create_table(
            "whatsapp_imports",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(250), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("original_filename", sa.String(255), nullable=False),
            sa.Column("content_hash", sa.String(64), nullable=False),
            sa.Column("detected_format", sa.String(60), nullable=False, server_default="android"),
            sa.Column("date_order", sa.String(16), nullable=False, server_default="dmy"),
            sa.Column("senders_json", sa.Text(), nullable=True),
            sa.Column("message_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("system_message_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("first_message_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("original_content", sa.Text(), nullable=False),
            sa.Column("status", sa.String(40), nullable=False, server_default="imported"),
            sa.Column("analysis_status", sa.String(40), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_whatsapp_imports_workspace_id", "whatsapp_imports", ["workspace_id"])
        op.create_index("ix_whatsapp_imports_project_id", "whatsapp_imports", ["project_id"])
        op.create_index("ix_whatsapp_imports_content_hash", "whatsapp_imports", ["content_hash"])

    if "whatsapp_messages" not in tables:
        op.create_table(
            "whatsapp_messages",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("import_id", sa.Integer(), sa.ForeignKey("whatsapp_imports.id", ondelete="CASCADE"), nullable=False),
            sa.Column("seq", sa.Integer(), nullable=False),
            sa.Column("sender", sa.String(180), nullable=True),
            sa.Column("timestamp_raw", sa.String(80), nullable=False),
            sa.Column("date_label", sa.String(40), nullable=True),
            sa.Column("time_label", sa.String(40), nullable=True),
            sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("is_system_message", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_media_omitted", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("line_number", sa.Integer(), nullable=False, server_default="1"),
            sa.UniqueConstraint("import_id", "seq", name="uq_whatsapp_messages_import_seq"),
        )
        op.create_index("ix_whatsapp_messages_import_id", "whatsapp_messages", ["import_id"])
        op.create_index("ix_whatsapp_messages_sender", "whatsapp_messages", ["sender"])

    if "communication_change_alerts" not in tables:
        op.create_table(
            "communication_change_alerts",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("alert_kind", sa.String(30), nullable=False),
            sa.Column("change_category", sa.String(50), nullable=False),
            sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("title", sa.String(250), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("impact_assessment", sa.Text(), nullable=True),
            sa.Column("existing_entity_type", sa.String(40), nullable=True),
            sa.Column("existing_entity_id", sa.Integer(), nullable=True),
            sa.Column("existing_statement", sa.Text(), nullable=True),
            sa.Column("existing_source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("existing_quote", sa.Text(), nullable=True),
            sa.Column("existing_speaker", sa.String(150), nullable=True),
            sa.Column("existing_date_label", sa.String(80), nullable=True),
            sa.Column("new_source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("new_suggestion_id", sa.Integer(), sa.ForeignKey("transcript_suggestions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("new_statement", sa.Text(), nullable=False),
            sa.Column("new_quote", sa.Text(), nullable=True),
            sa.Column("new_speaker", sa.String(150), nullable=True),
            sa.Column("new_date_label", sa.String(80), nullable=True),
            sa.Column("confidence_score", sa.Float(), nullable=True),
            sa.Column("detection_method", sa.String(40), nullable=False, server_default="heuristic"),
            sa.Column("fingerprint", sa.String(64), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
            sa.Column("resolved_value", sa.Text(), nullable=True),
            sa.Column("resolved_date_text", sa.String(80), nullable=True),
            sa.Column("resolution_note", sa.Text(), nullable=True),
            sa.Column("resolved_by", sa.String(150), nullable=True),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("applied_entity_type", sa.String(40), nullable=True),
            sa.Column("applied_entity_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("project_id", "fingerprint", name="uq_change_alerts_project_fingerprint"),
        )
        op.create_index("ix_change_alerts_project_id", "communication_change_alerts", ["project_id"])
        op.create_index("ix_change_alerts_status", "communication_change_alerts", ["status"])
        op.create_index("ix_change_alerts_kind", "communication_change_alerts", ["alert_kind"])

    if "communication_audit_logs" not in tables:
        op.create_table(
            "communication_audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
            sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("alert_id", sa.Integer(), sa.ForeignKey("communication_change_alerts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("suggestion_id", sa.Integer(), sa.ForeignKey("transcript_suggestions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("entity_type", sa.String(50), nullable=False),
            sa.Column("entity_id", sa.Integer(), nullable=True),
            sa.Column("action", sa.String(60), nullable=False),
            sa.Column("previous_value", sa.Text(), nullable=True),
            sa.Column("new_value", sa.Text(), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("actor_name", sa.String(150), nullable=False, server_default="Workspace Owner"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_comm_audit_project_id", "communication_audit_logs", ["project_id"])
        op.create_index("ix_comm_audit_created_at", "communication_audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("communication_audit_logs")
    op.drop_table("communication_change_alerts")
    op.drop_table("whatsapp_messages")
    op.drop_table("whatsapp_imports")
    op.drop_table("audio_recordings")
