"""Phase C: Live transcription chunks, extension pairing & token tables

Revision ID: 0004_live_transcription
Revises: 0003_meetings
Create Date: 2026-12-21 01:49:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_live_transcription"
down_revision: Union[str, None] = "0003_meetings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    meeting_cols = {c["name"] for c in inspector.get_columns("meetings")} if "meetings" in tables else set()
    for name, col in [
        ("stt_provider", sa.Column("stt_provider", sa.String(40), nullable=True)),
        ("estimated_cost_usd", sa.Column("estimated_cost_usd", sa.Float(), nullable=True)),
        ("started_at", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True)),
        ("ended_at", sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True)),
    ]:
        if name not in meeting_cols:
            op.add_column("meetings", col)

    if "transcript_chunks" not in tables:
        op.create_table(
            "transcript_chunks",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "workspace_id",
                sa.Integer(),
                sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "meeting_id",
                sa.Integer(),
                sa.ForeignKey("meetings.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("seq", sa.Integer(), nullable=False),
            sa.Column("channel", sa.Integer(), nullable=False),
            sa.Column("speaker", sa.String(120), nullable=False),
            sa.Column("text", sa.Text(), nullable=False),
            sa.Column("start_ms", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("end_ms", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_final", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("confidence", sa.Float(), nullable=True),
            sa.Column("provider", sa.String(40), nullable=False, server_default="deepgram"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("meeting_id", "seq", name="uq_transcript_chunks_meeting_seq"),
        )
        op.create_index("ix_transcript_chunks_workspace_id", "transcript_chunks", ["workspace_id"])
        op.create_index("ix_transcript_chunks_meeting_id", "transcript_chunks", ["meeting_id"])

    if "extension_pairing_codes" not in tables:
        op.create_table(
            "extension_pairing_codes",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "workspace_id",
                sa.Integer(),
                sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("code", sa.String(16), nullable=False, unique=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_extension_pairing_codes_code", "extension_pairing_codes", ["code"], unique=True)

    if "extension_tokens" not in tables:
        op.create_table(
            "extension_tokens",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "workspace_id",
                sa.Integer(),
                sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("label", sa.String(120), nullable=False, server_default="Chrome Extension"),
            sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_extension_tokens_token_hash", "extension_tokens", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_table("extension_tokens")
    op.drop_table("extension_pairing_codes")
    op.drop_table("transcript_chunks")
