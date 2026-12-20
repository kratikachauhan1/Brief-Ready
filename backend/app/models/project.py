from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.approval import Approval
    from app.models.brief import ProjectBrief
    from app.models.question import ClientQuestion
    from app.models.requirement import Requirement
    from app.models.source import Source


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    project_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checklist_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="draft",
        index=True,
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
