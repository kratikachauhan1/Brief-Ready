from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.project import Project
    from app.models.source import Source


class Meeting(Base):
    """Scheduled or completed client meeting linked to a workspace, client, and project."""

    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timezone: Mapped[str] = mapped_column(String(80), nullable=False, default="UTC")
    attendees_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Google Calendar & Meet metadata
    calendar_event_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, unique=True)
    calendar_html_link: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    meet_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    meeting_code: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    conference_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending"
    )  # pending | ready | failed | none

    # Meeting & future transcription lifecycle
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="scheduled", index=True
    )  # scheduled | in_progress | completed | cancelled
    transcription_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="not_started"
    )  # not_started | recording | processing | completed | failed
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    stt_provider: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    estimated_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    project: Mapped["Project"] = relationship()
    client: Mapped[Optional["Client"]] = relationship()
    source: Mapped[Optional["Source"]] = relationship()
