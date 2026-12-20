from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.evidence import EvidenceReference
    from app.models.project import Project
    from app.models.transcript_suggestion import TranscriptSuggestion


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (
        UniqueConstraint("project_id", "external_ref", name="uq_sources_project_external_ref"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    client_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="manual_conversation",
    )
    participants: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    external_ref: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Optional transcript & meeting metadata (manual imports & Meet transcripts)
    meeting_title: Mapped[Optional[str]] = mapped_column(String(250), nullable=True)
    meeting_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    meeting_ref: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    file_format: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    speakers_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    original_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    project: Mapped["Project"] = relationship(back_populates="sources")
    evidence_references: Mapped[List["EvidenceReference"]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
    )
    suggestions: Mapped[List["TranscriptSuggestion"]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        order_by="TranscriptSuggestion.id",
    )
