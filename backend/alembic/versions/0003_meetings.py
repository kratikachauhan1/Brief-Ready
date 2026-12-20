"""Phase A: Add meetings table for Google Calendar Meet scheduling

Revision ID: 0003_meetings
Revises: 0002_transcript_import
Create Date: 2026-12-21 00:16:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_meetings"
down_revision: Union[str, None] = "0002_transcript_import"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "meetings" in inspector.get_table_names():
        return

    op.create_table(
        "meetings",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            sa.Integer(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "client_id",
            sa.Integer(),
            sa.ForeignKey("clients.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "project_id",
            sa.Integer(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.Integer(),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(250), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timezone", sa.String(80), nullable=False, server_default="UTC"),
        sa.Column("attendees_json", sa.Text(), nullable=True),
        sa.Column("calendar_event_id", sa.String(255), nullable=True, unique=True),
        sa.Column("calendar_html_link", sa.String(1000), nullable=True),
        sa.Column("meet_link", sa.String(500), nullable=True),
        sa.Column("meeting_code", sa.String(60), nullable=True),
        sa.Column(
            "conference_status",
            sa.String(40),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "status",
            sa.String(40),
            nullable=False,
            server_default="scheduled",
        ),
        sa.Column(
            "transcription_status",
            sa.String(40),
            nullable=False,
            server_default="not_started",
        ),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_meetings_workspace_id", "meetings", ["workspace_id"])
    op.create_index("ix_meetings_client_id", "meetings", ["client_id"])
    op.create_index("ix_meetings_project_id", "meetings", ["project_id"])
    op.create_index("ix_meetings_source_id", "meetings", ["source_id"])
    op.create_index("ix_meetings_start_time", "meetings", ["start_time"])
    op.create_index("ix_meetings_status", "meetings", ["status"])


def downgrade() -> None:
    op.drop_table("meetings")
