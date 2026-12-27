from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.source import Source


class TranscriptSuggestion(Base):
    """AI-extracted transcript item requiring human approval before mutating project records."""

    __tablename__ = "transcript_suggestions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # requirement | decision | deliverable | action_item | commitment | deadline | unresolved_question
    suggestion_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(30), nullable=False, default="medium")
    owner_party: Mapped[str] = mapped_column(
        String(30), nullable=False, default="unspecified"
    )  # freelancer | client | shared | unspecified
    due_date_text: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    # Evidence linking back to the original transcript
    exact_quotation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    speaker: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    timestamp_label: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    start_offset: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    end_offset: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Round 3 enrichment: confirmed_decision | suggestion | discussion | instruction | unspecified
    classification: Mapped[str] = mapped_column(
        String(40), nullable=False, default="unspecified"
    )
    source_date_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    edited_by_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    linked_task_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )

    # Human approval lifecycle: pending | approved | dismissed
    approval_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending", index=True
    )
    applied_entity_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    applied_entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    source: Mapped["Source"] = relationship(back_populates="suggestions")
