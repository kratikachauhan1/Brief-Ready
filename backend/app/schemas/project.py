from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.approval import ApprovalResponse
from app.schemas.common import ORMModel
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.pm import PriorityLiteral, ProjectStatusLiteral
from app.schemas.requirement import RequirementResponse
from app.schemas.review import ClientQuestionResponse
from app.schemas.source import SourceResponse


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    project_type: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=2000)
    client_id: Optional[int] = None
    status: ProjectStatusLiteral = "planning"
    priority: PriorityLiteral = "medium"
    start_date: Optional[date] = None
    target_end_date: Optional[date] = None
    budget: Optional[Decimal] = Field(default=None, ge=0)
    currency: str = Field(default="USD", max_length=10)
    initial_conversation: Optional[str] = Field(
        default=None,
        description="Optional client conversation text saved as the initial project source",
    )
    conversation_title: Optional[str] = Field(default=None, max_length=200)
    source_type: str = Field(default="manual_conversation", max_length=50)
    participants: Optional[str] = Field(default=None, max_length=500)
    analyze_initial: bool = Field(
        default=True,
        description="Run AI extraction on initial_conversation when provided",
    )


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    project_type: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=2000)
    client_id: Optional[int] = None
    owner_id: Optional[int] = None
    status: Optional[ProjectStatusLiteral] = None
    priority: Optional[PriorityLiteral] = None
    start_date: Optional[date] = None
    target_end_date: Optional[date] = None
    budget: Optional[Decimal] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, max_length=10)


class ProjectSummary(ORMModel):
    id: int
    workspace_id: Optional[int] = None
    client_id: Optional[int] = None
    client_name: Optional[str] = None
    owner_id: Optional[int] = None
    name: str
    project_type: str
    description: Optional[str] = None
    status: str
    priority: str = "medium"
    start_date: Optional[date] = None
    target_end_date: Optional[date] = None
    budget: Optional[Decimal] = None
    currency: str = "USD"
    source_count: int = 0
    requirement_count: int = 0
    missing_info_count: int = 0
    conflict_count: int = 0
    approval_count: int = 0
    task_count: int = 0
    completed_task_count: int = 0
    overdue_task_count: int = 0
    milestone_count: int = 0
    completed_milestone_count: int = 0
    pending_feedback_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProjectDetail(ORMModel):
    id: int
    workspace_id: Optional[int] = None
    client_id: Optional[int] = None
    client_name: Optional[str] = None
    owner_id: Optional[int] = None
    name: str
    project_type: str
    description: Optional[str] = None
    status: str
    priority: str = "medium"
    start_date: Optional[date] = None
    target_end_date: Optional[date] = None
    budget: Optional[Decimal] = None
    currency: str = "USD"
    archived_at: Optional[datetime] = None
    task_count: int = 0
    completed_task_count: int = 0
    overdue_task_count: int = 0
    milestone_count: int = 0
    completed_milestone_count: int = 0
    pending_feedback_count: int = 0
    open_commitment_count: int = 0
    link_count: int = 0
    created_at: datetime
    updated_at: datetime
    sources: List[SourceResponse] = []
    requirements: List[RequirementResponse] = []
    questions: List[ClientQuestionResponse] = []
    approvals: List[ApprovalResponse] = []
    latest_analysis: Optional[AnalysisResultSummary] = None
