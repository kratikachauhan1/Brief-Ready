from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.approval import Approval
    from app.models.evidence import EvidenceReference
    from app.models.project import Project
    from app.models.question import ClientQuestion
    from app.models.requirement_history import RequirementHistory


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="functional",
    )
    priority: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="medium",
    )
    # AI extraction status: STATED | UNCLEAR | MISSING | CONFLICT
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="STATED",
        index=True,
    )
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actor_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="client_request",
    )
    polarity: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="requirement",
    )
    checklist_field: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    previous_statement: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    conflict_resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    conflict_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="pending",
    )
    is_missing_info: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_conflict: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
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

    project: Mapped["Project"] = relationship(back_populates="requirements")
    evidence_references: Mapped[List["EvidenceReference"]] = relationship(
        back_populates="requirement",
        cascade="all, delete-orphan",
    )
    approvals: Mapped[List["Approval"]] = relationship(
        back_populates="requirement",
        cascade="all, delete-orphan",
    )
    history_entries: Mapped[List["RequirementHistory"]] = relationship(
        back_populates="requirement",
        cascade="all, delete-orphan",
        order_by="desc(RequirementHistory.created_at)",
    )
    questions: Mapped[List["ClientQuestion"]] = relationship(
        back_populates="requirement",
        cascade="all, delete-orphan",
    )
