from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.approval import Approval
    from app.models.brief import ProjectBrief
    from app.models.client import Client
    from app.models.project_management import (
        ActivityEvent,
        ClientFeedback,
        Commitment,
        Milestone,
        ProjectLink,
        Task,
    )
    from app.models.question import ClientQuestion
    from app.models.requirement import Requirement
    from app.models.source import Source
    from app.models.workspace import User, Workspace


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    client_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    project_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checklist_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Supports PM statuses (planning, not_started, in_progress, on_hold, waiting_for_client,
    # in_review, completed, cancelled) plus legacy brief statuses (draft, source_added, approved).
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="planning",
        index=True,
    )
    priority: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="medium",
        index=True,
    )
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    target_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    budget: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    archived_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    workspace: Mapped[Optional["Workspace"]] = relationship(back_populates="projects")
    client: Mapped[Optional["Client"]] = relationship(back_populates="projects")
    owner: Mapped[Optional["User"]] = relationship()

    sources: Mapped[List["Source"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(Source.created_at)",
    )
    requirements: Mapped[List["Requirement"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(Requirement.created_at)",
    )
    approvals: Mapped[List["Approval"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(Approval.created_at)",
    )
    questions: Mapped[List["ClientQuestion"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ClientQuestion.id",
    )
    brief: Mapped[Optional["ProjectBrief"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        uselist=False,
    )
    milestones: Mapped[List["Milestone"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Milestone.position, Milestone.due_date, Milestone.id",
    )
    tasks: Mapped[List["Task"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Task.position, Task.due_date, Task.id",
    )
    feedback_items: Mapped[List["ClientFeedback"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(ClientFeedback.date_received), desc(ClientFeedback.id)",
    )
    commitments: Mapped[List["Commitment"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(Commitment.created_at), desc(Commitment.id)",
    )
    links: Mapped[List["ProjectLink"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(ProjectLink.created_at), desc(ProjectLink.id)",
    )
    activity_events: Mapped[List["ActivityEvent"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(ActivityEvent.created_at), desc(ActivityEvent.id)",
    )
