from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.project_management import ActivityEvent, ProjectLink
    from app.models.workspace import Workspace


class Client(Base):
    """Client profile linked to a workspace and one or more projects."""

    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    company_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    workspace: Mapped["Workspace"] = relationship(back_populates="clients")
    projects: Mapped[List["Project"]] = relationship(
        back_populates="client",
        order_by="desc(Project.updated_at)",
    )
    links: Mapped[List["ProjectLink"]] = relationship(
        back_populates="client",
        order_by="desc(ProjectLink.created_at)",
    )
    activity_events: Mapped[List["ActivityEvent"]] = relationship(
        back_populates="client",
        order_by="desc(ActivityEvent.created_at)",
    )
