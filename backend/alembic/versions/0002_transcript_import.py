"""Add manual transcript import metadata on sources and transcript_suggestions table

Revision ID: 0002_transcript_import
Revises: 0001_priority1_pm_foundation
Create Date: 2026-12-20 23:42:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_transcript_import"
down_revision: Union[str, None] = "0001_priority1_pm_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(inspector: sa.Inspector, name: str) -> bool:
    return name in inspector.get_table_names()


def _cols(inspector: sa.Inspector, name: str) -> set[str]:
    if not _has_table(inspector, name):
        return set()
    return {c["name"] for c in inspector.get_columns(name)}


def _indexes(inspector: sa.Inspector, name: str) -> set[str]:
    if not _has_table(inspector, name):
        return set()
    return {i["name"] for i in inspector.get_indexes(name) if i.get("name")}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    source_cols = _cols(inspector, "sources")
    new_source_cols = [
        ("client_id", sa.Column("client_id", sa.Integer(), nullable=True)),
        ("meeting_title", sa.Column("meeting_title", sa.String(250), nullable=True)),
        ("meeting_date", sa.Column("meeting_date", sa.Date(), nullable=True)),
        ("meeting_ref", sa.Column("meeting_ref", sa.String(500), nullable=True)),
        ("file_name", sa.Column("file_name", sa.String(255), nullable=True)),
        ("file_format", sa.Column("file_format", sa.String(20), nullable=True)),
        ("content_hash", sa.Column("content_hash", sa.String(64), nullable=True)),
        ("speakers_json", sa.Column("speakers_json", sa.Text(), nullable=True)),
        ("original_content", sa.Column("original_content", sa.Text(), nullable=True)),
    ]
    for col_name, col_obj in new_source_cols:
        if col_name not in source_cols:
            op.add_column("sources", col_obj)

    source_idx = _indexes(inspector, "sources")
    if "ix_sources_client_id" not in source_idx:
        op.create_index("ix_sources_client_id", "sources", ["client_id"])
    if "ix_sources_content_hash" not in source_idx:
        op.create_index("ix_sources_content_hash", "sources", ["content_hash"])

    if not _has_table(inspector, "transcript_suggestions"):
        op.create_table(
            "transcript_suggestions",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "workspace_id",
                sa.Integer(),
                sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
                nullable=False,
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
                sa.ForeignKey("sources.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("suggestion_type", sa.String(40), nullable=False),
            sa.Column("title", sa.String(250), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("priority", sa.String(30), nullable=False, server_default="medium"),
            sa.Column(
                "owner_party",
                sa.String(30),
                nullable=False,
                server_default="unspecified",
            ),
            sa.Column("due_date_text", sa.String(120), nullable=True),
            sa.Column("exact_quotation", sa.Text(), nullable=True),
            sa.Column("speaker", sa.String(150), nullable=True),
            sa.Column("timestamp_label", sa.String(60), nullable=True),
            sa.Column("start_offset", sa.Integer(), nullable=True),
            sa.Column("end_offset", sa.Integer(), nullable=True),
            sa.Column(
                "is_verified",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
            sa.Column("confidence_score", sa.Float(), nullable=True),
            sa.Column("rationale", sa.Text(), nullable=True),
            sa.Column(
                "approval_status",
                sa.String(30),
                nullable=False,
                server_default="pending",
            ),
            sa.Column("applied_entity_type", sa.String(40), nullable=True),
            sa.Column("applied_entity_id", sa.Integer(), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_transcript_suggestions_workspace_id",
            "transcript_suggestions",
            ["workspace_id"],
        )
        op.create_index(
            "ix_transcript_suggestions_project_id",
            "transcript_suggestions",
            ["project_id"],
        )
        op.create_index(
            "ix_transcript_suggestions_source_id",
            "transcript_suggestions",
            ["source_id"],
        )
        op.create_index(
            "ix_transcript_suggestions_type",
            "transcript_suggestions",
            ["suggestion_type"],
        )
        op.create_index(
            "ix_transcript_suggestions_approval_status",
            "transcript_suggestions",
            ["approval_status"],
        )


def downgrade() -> None:
    op.drop_table("transcript_suggestions")
    op.drop_index("ix_sources_content_hash", table_name="sources")
    op.drop_index("ix_sources_client_id", table_name="sources")
