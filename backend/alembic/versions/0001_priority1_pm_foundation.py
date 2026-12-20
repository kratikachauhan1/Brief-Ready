"""Priority 1: Workspace, User, Client & Project Management foundation

Revision ID: 0001_priority1_pm_foundation
Revises:
Create Date: 2026-12-20 22:45:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_priority1_pm_foundation"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _column_names(inspector: sa.Inspector, table_name: str) -> set[str]:
    if not _has_table(inspector, table_name):
        return set()
    return {col["name"] for col in inspector.get_columns(table_name)}


def _index_names(inspector: sa.Inspector, table_name: str) -> set[str]:
    if not _has_table(inspector, table_name):
        return set()
    return {idx["name"] for idx in inspector.get_indexes(table_name) if idx.get("name")}


def _create_base_tables_if_missing(inspector: sa.Inspector) -> None:
    """Support fresh empty databases without altering existing tables."""
    if not _has_table(inspector, "projects"):
        op.create_table(
            "projects",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("project_type", sa.String(100), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("checklist_json", sa.Text(), nullable=True),
            sa.Column("status", sa.String(50), nullable=False, server_default="planning"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "sources"):
        op.create_table(
            "sources",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "project_id",
                sa.Integer(),
                sa.ForeignKey("projects.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column(
                "source_type",
                sa.String(50),
                nullable=False,
                server_default="manual_conversation",
            ),
            sa.Column("participants", sa.String(500), nullable=True),
            sa.Column("raw_content", sa.Text(), nullable=False),
            sa.Column("external_ref", sa.String(500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "requirements"):
        op.create_table(
            "requirements",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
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
            sa.Column("code", sa.String(40), nullable=True),
            sa.Column("title", sa.String(250), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("category", sa.String(50), nullable=False, server_default="functional"),
            sa.Column("priority", sa.String(30), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(50), nullable=False, server_default="STATED"),
            sa.Column("confidence_score", sa.Float(), nullable=True),
            sa.Column("explanation", sa.Text(), nullable=True),
            sa.Column(
                "actor_type", sa.String(50), nullable=False, server_default="client_request"
            ),
            sa.Column(
                "polarity", sa.String(50), nullable=False, server_default="requirement"
            ),
            sa.Column("checklist_field", sa.String(120), nullable=True),
            sa.Column("previous_statement", sa.Text(), nullable=True),
            sa.Column("conflict_resolution_note", sa.Text(), nullable=True),
            sa.Column(
                "conflict_resolved", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column(
                "approval_status", sa.String(40), nullable=False, server_default="pending"
            ),
            sa.Column(
                "is_missing_info", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column(
                "has_conflict", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "evidence_references"):
        op.create_table(
            "evidence_references",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "requirement_id",
                sa.Integer(),
                sa.ForeignKey("requirements.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "source_id",
                sa.Integer(),
                sa.ForeignKey("sources.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("excerpt", sa.Text(), nullable=False),
            sa.Column("speaker", sa.String(150), nullable=True),
            sa.Column("timestamp_label", sa.String(50), nullable=True),
            sa.Column("start_offset", sa.Integer(), nullable=True),
            sa.Column("end_offset", sa.Integer(), nullable=True),
            sa.Column(
                "is_verified", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "requirement_history"):
        op.create_table(
            "requirement_history",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "requirement_id",
                sa.Integer(),
                sa.ForeignKey("requirements.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("change_type", sa.String(50), nullable=False),
            sa.Column("previous_status", sa.String(50), nullable=True),
            sa.Column("new_status", sa.String(50), nullable=True),
            sa.Column("previous_description", sa.Text(), nullable=True),
            sa.Column("new_description", sa.Text(), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("changed_by", sa.String(120), nullable=False, server_default="reviewer"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "approvals"):
        op.create_table(
            "approvals",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "project_id",
                sa.Integer(),
                sa.ForeignKey("projects.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "requirement_id",
                sa.Integer(),
                sa.ForeignKey("requirements.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("reviewer_name", sa.String(150), nullable=False),
            sa.Column("decision", sa.String(40), nullable=False, server_default="pending"),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "client_questions"):
        op.create_table(
            "client_questions",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "project_id",
                sa.Integer(),
                sa.ForeignKey("projects.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "requirement_id",
                sa.Integer(),
                sa.ForeignKey("requirements.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("checklist_field", sa.String(120), nullable=True),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("rationale", sa.Text(), nullable=True),
            sa.Column("answer_text", sa.Text(), nullable=True),
            sa.Column("status", sa.String(40), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "project_briefs"):
        op.create_table(
            "project_briefs",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "project_id",
                sa.Integer(),
                sa.ForeignKey("projects.id", ondelete="CASCADE"),
                nullable=False,
                unique=True,
            ),
            sa.Column("project_overview", sa.Text(), nullable=False, server_default=""),
            sa.Column("client_objectives", sa.Text(), nullable=False, server_default=""),
            sa.Column("delivery_timeline", sa.Text(), nullable=False, server_default=""),
            sa.Column("additional_notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("approval_status", sa.String(40), nullable=False, server_default="draft"),
            sa.Column("approved_by", sa.String(150), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    if not _has_table(inspector, "google_oauth_tokens"):
        op.create_table(
            "google_oauth_tokens",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("provider", sa.String(50), nullable=False, server_default="google_meet"),
            sa.Column("account_email", sa.String(255), nullable=True),
            sa.Column("account_name", sa.String(255), nullable=True),
            sa.Column("access_token", sa.Text(), nullable=False),
            sa.Column("refresh_token", sa.Text(), nullable=True),
            sa.Column("token_type", sa.String(50), nullable=False, server_default="Bearer"),
            sa.Column("scope", sa.Text(), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    _create_base_tables_if_missing(inspector)
    inspector = sa.inspect(bind)

    # 1. Workspace & User foundation
    if not _has_table(inspector, "users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("email", sa.String(255), nullable=False, unique=True),
            sa.Column("full_name", sa.String(150), nullable=False),
            sa.Column("password_hash", sa.String(255), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column(
                "is_local_default", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if not _has_table(inspector, "workspaces"):
        op.create_table(
            "workspaces",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("slug", sa.String(120), nullable=False, unique=True),
            sa.Column(
                "workspace_type",
                sa.String(30),
                nullable=False,
                server_default="individual",
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_workspaces_slug", "workspaces", ["slug"], unique=True)

    if not _has_table(inspector, "workspace_members"):
        op.create_table(
            "workspace_members",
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
            sa.Column("role", sa.String(30), nullable=False, server_default="owner"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint(
                "workspace_id", "user_id", name="uq_workspace_members_ws_user"
            ),
        )
        op.create_index(
            "ix_workspace_members_workspace_id", "workspace_members", ["workspace_id"]
        )
        op.create_index("ix_workspace_members_user_id", "workspace_members", ["user_id"])

    # 2. Clients
    if not _has_table(inspector, "clients"):
        op.create_table(
            "clients",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "workspace_id",
                sa.Integer(),
                sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("company_name", sa.String(200), nullable=True),
            sa.Column("email", sa.String(255), nullable=True),
            sa.Column("phone", sa.String(60), nullable=True),
            sa.Column("website", sa.String(500), nullable=True),
            sa.Column("company_info", sa.Text(), nullable=True),
            sa.Column("contact_info", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_clients_workspace_id", "clients", ["workspace_id"])
        op.create_index("ix_clients_name", "clients", ["name"])

    # 3. Extend projects non-destructively (ADD COLUMN only so child FKs stay intact)
    project_cols = _column_names(inspector, "projects")
    project_indexes = _index_names(inspector, "projects")
    project_new_columns = [
        ("workspace_id", sa.Column("workspace_id", sa.Integer(), nullable=True)),
        ("client_id", sa.Column("client_id", sa.Integer(), nullable=True)),
        ("owner_id", sa.Column("owner_id", sa.Integer(), nullable=True)),
        (
            "priority",
            sa.Column("priority", sa.String(30), nullable=False, server_default="medium"),
        ),
        ("start_date", sa.Column("start_date", sa.Date(), nullable=True)),
        ("target_end_date", sa.Column("target_end_date", sa.Date(), nullable=True)),
        ("budget", sa.Column("budget", sa.Numeric(12, 2), nullable=True)),
        (
            "currency",
            sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        ),
        ("archived_at", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True)),
    ]
    for col_name, col_obj in project_new_columns:
        if col_name not in project_cols:
            op.add_column("projects", col_obj)

    for idx_name, cols in [
        ("ix_projects_workspace_id", ["workspace_id"]),
        ("ix_projects_client_id", ["client_id"]),
        ("ix_projects_owner_id", ["owner_id"]),
        ("ix_projects_priority", ["priority"]),
        ("ix_projects_target_end_date", ["target_end_date"]),
    ]:
        if idx_name not in project_indexes:
            op.create_index(idx_name, "projects", cols)

    # 4. Core PM tables
    if not _has_table(inspector, "milestones"):
        op.create_table(
            "milestones",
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
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("due_date", sa.Date(), nullable=True),
            sa.Column(
                "status", sa.String(40), nullable=False, server_default="not_started"
            ),
            sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_milestones_workspace_id", "milestones", ["workspace_id"])
        op.create_index("ix_milestones_project_id", "milestones", ["project_id"])
        op.create_index("ix_milestones_due_date", "milestones", ["due_date"])
        op.create_index("ix_milestones_status", "milestones", ["status"])

    if not _has_table(inspector, "tasks"):
        op.create_table(
            "tasks",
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
                "milestone_id",
                sa.Integer(),
                sa.ForeignKey("milestones.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "assignee_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "source_id",
                sa.Integer(),
                sa.ForeignKey("sources.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("title", sa.String(250), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column(
                "status", sa.String(40), nullable=False, server_default="not_started"
            ),
            sa.Column("priority", sa.String(30), nullable=False, server_default="medium"),
            sa.Column("due_date", sa.Date(), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_tasks_workspace_id", "tasks", ["workspace_id"])
        op.create_index("ix_tasks_project_id", "tasks", ["project_id"])
        op.create_index("ix_tasks_milestone_id", "tasks", ["milestone_id"])
        op.create_index("ix_tasks_assignee_id", "tasks", ["assignee_id"])
        op.create_index("ix_tasks_status", "tasks", ["status"])
        op.create_index("ix_tasks_priority", "tasks", ["priority"])
        op.create_index("ix_tasks_due_date", "tasks", ["due_date"])

    if not _has_table(inspector, "client_feedback"):
        op.create_table(
            "client_feedback",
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
            sa.Column("deliverable", sa.String(200), nullable=True),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("date_received", sa.Date(), nullable=False),
            sa.Column(
                "status", sa.String(40), nullable=False, server_default="new_feedback"
            ),
            sa.Column("response_notes", sa.Text(), nullable=True),
            sa.Column(
                "action_required", sa.Boolean(), nullable=False, server_default=sa.true()
            ),
            sa.Column(
                "approval_status", sa.String(40), nullable=False, server_default="pending"
            ),
            sa.Column(
                "source_id",
                sa.Integer(),
                sa.ForeignKey("sources.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_client_feedback_workspace_id", "client_feedback", ["workspace_id"]
        )
        op.create_index("ix_client_feedback_project_id", "client_feedback", ["project_id"])
        op.create_index(
            "ix_client_feedback_date_received", "client_feedback", ["date_received"]
        )
        op.create_index("ix_client_feedback_status", "client_feedback", ["status"])

    if not _has_table(inspector, "commitments"):
        op.create_table(
            "commitments",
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
            sa.Column("kind", sa.String(30), nullable=False, server_default="commitment"),
            sa.Column("party", sa.String(30), nullable=False, server_default="freelancer"),
            sa.Column("title", sa.String(250), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("due_date", sa.Date(), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column(
                "source_id",
                sa.Integer(),
                sa.ForeignKey("sources.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "requirement_id",
                sa.Integer(),
                sa.ForeignKey("requirements.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_commitments_workspace_id", "commitments", ["workspace_id"])
        op.create_index("ix_commitments_project_id", "commitments", ["project_id"])
        op.create_index("ix_commitments_kind", "commitments", ["kind"])
        op.create_index("ix_commitments_due_date", "commitments", ["due_date"])
        op.create_index("ix_commitments_status", "commitments", ["status"])

    if not _has_table(inspector, "project_links"):
        op.create_table(
            "project_links",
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
                nullable=True,
            ),
            sa.Column(
                "client_id",
                sa.Integer(),
                sa.ForeignKey("clients.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("url", sa.String(1000), nullable=False),
            sa.Column("link_type", sa.String(40), nullable=False, server_default="document"),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_project_links_workspace_id", "project_links", ["workspace_id"])
        op.create_index("ix_project_links_project_id", "project_links", ["project_id"])
        op.create_index("ix_project_links_client_id", "project_links", ["client_id"])

    if not _has_table(inspector, "activity_events"):
        op.create_table(
            "activity_events",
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
                nullable=True,
            ),
            sa.Column(
                "client_id",
                sa.Integer(),
                sa.ForeignKey("clients.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("entity_type", sa.String(50), nullable=False),
            sa.Column("entity_id", sa.Integer(), nullable=True),
            sa.Column("action", sa.String(50), nullable=False),
            sa.Column("summary", sa.String(500), nullable=False),
            sa.Column("details_json", sa.Text(), nullable=True),
            sa.Column(
                "actor_name",
                sa.String(150),
                nullable=False,
                server_default="Workspace User",
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_activity_events_workspace_id", "activity_events", ["workspace_id"]
        )
        op.create_index("ix_activity_events_project_id", "activity_events", ["project_id"])
        op.create_index("ix_activity_events_client_id", "activity_events", ["client_id"])
        op.create_index(
            "ix_activity_events_entity_type", "activity_events", ["entity_type"]
        )
        op.create_index("ix_activity_events_created_at", "activity_events", ["created_at"])

    # 5. Prevent duplicate external_ref imports on sources (NULLs allowed multiple times)
    source_indexes = _index_names(inspector, "sources")
    if "uq_sources_project_external_ref" not in source_indexes:
        op.create_index(
            "uq_sources_project_external_ref",
            "sources",
            ["project_id", "external_ref"],
            unique=True,
        )

    # 6. Extend google_oauth_tokens with workspace_id safely while keeping existing tokens
    oauth_cols = _column_names(inspector, "google_oauth_tokens")
    if "workspace_id" not in oauth_cols:
        with op.batch_alter_table("google_oauth_tokens") as batch_op:
            batch_op.add_column(sa.Column("workspace_id", sa.Integer(), nullable=True))
            batch_op.create_index(
                "ix_google_oauth_tokens_workspace_id", ["workspace_id"]
            )
            # Rebuild drops SQLite inline unique(provider); add composite unique below.
            batch_op.create_unique_constraint(
                "uq_google_oauth_ws_provider", ["workspace_id", "provider"]
            )

    # 7. Seed default local User & Personal Workspace and backfill existing rows
    now = datetime.now(timezone.utc)
    user_id = bind.execute(
        sa.text("SELECT id FROM users WHERE email = :email"),
        {"email": "local@briefready.app"},
    ).scalar()
    if user_id is None:
        bind.execute(
            sa.text(
                "INSERT INTO users (email, full_name, password_hash, is_active, is_local_default, created_at, updated_at) "
                "VALUES (:email, :full_name, NULL, :is_active, :is_local_default, :now, :now)"
            ),
            {
                "email": "local@briefready.app",
                "full_name": "Workspace Owner",
                "is_active": True,
                "is_local_default": True,
                "now": now,
            },
        )
        user_id = bind.execute(
            sa.text("SELECT id FROM users WHERE email = :email"),
            {"email": "local@briefready.app"},
        ).scalar()

    ws_id = bind.execute(
        sa.text("SELECT id FROM workspaces WHERE slug = :slug"),
        {"slug": "personal"},
    ).scalar()
    if ws_id is None:
        bind.execute(
            sa.text(
                "INSERT INTO workspaces (name, slug, workspace_type, created_at, updated_at) "
                "VALUES (:name, :slug, :wtype, :now, :now)"
            ),
            {
                "name": "Personal Workspace",
                "slug": "personal",
                "wtype": "individual",
                "now": now,
            },
        )
        ws_id = bind.execute(
            sa.text("SELECT id FROM workspaces WHERE slug = :slug"),
            {"slug": "personal"},
        ).scalar()

    member_exists = bind.execute(
        sa.text(
            "SELECT id FROM workspace_members WHERE workspace_id = :ws_id AND user_id = :user_id"
        ),
        {"ws_id": ws_id, "user_id": user_id},
    ).scalar()
    if member_exists is None:
        bind.execute(
            sa.text(
                "INSERT INTO workspace_members (workspace_id, user_id, role, created_at) "
                "VALUES (:ws_id, :user_id, 'owner', :now)"
            ),
            {"ws_id": ws_id, "user_id": user_id, "now": now},
        )

    bind.execute(
        sa.text("UPDATE projects SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
        {"ws_id": ws_id},
    )
    bind.execute(
        sa.text("UPDATE projects SET owner_id = :user_id WHERE owner_id IS NULL"),
        {"user_id": user_id},
    )
    bind.execute(
        sa.text(
            "UPDATE google_oauth_tokens SET workspace_id = :ws_id WHERE workspace_id IS NULL"
        ),
        {"ws_id": ws_id},
    )


def downgrade() -> None:
    # Conservative downgrade: only drop newly introduced Priority 1 tables and indexes.
    op.drop_index("uq_sources_project_external_ref", table_name="sources")
    op.drop_table("activity_events")
    op.drop_table("project_links")
    op.drop_table("commitments")
    op.drop_table("client_feedback")
    op.drop_table("tasks")
    op.drop_table("milestones")
    op.drop_table("clients")
    op.drop_table("workspace_members")
    op.drop_table("workspaces")
    op.drop_table("users")
