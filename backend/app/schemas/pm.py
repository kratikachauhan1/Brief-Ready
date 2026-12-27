from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

ProjectStatusLiteral = Literal[
    "planning",
    "not_started",
    "in_progress",
    "on_hold",
    "waiting_for_client",
    "in_review",
    "completed",
    "cancelled",
    # Legacy brief statuses kept for backward compatibility
    "draft",
    "source_added",
    "approved",
]
PriorityLiteral = Literal["low", "medium", "high", "urgent"]
TaskStatusLiteral = Literal[
    "not_started",
    "in_progress",
    "waiting_for_client",
    "in_review",
    "completed",
]
MilestoneStatusLiteral = Literal["not_started", "in_progress", "completed", "delayed"]
FeedbackStatusLiteral = Literal[
    "new_feedback",
    "under_review",
    "changes_required",
    "waiting_for_client",
    "approved",
    "resolved",
]
FeedbackApprovalLiteral = Literal["pending", "approved", "changes_requested"]
CommitmentKindLiteral = Literal["commitment", "decision"]
CommitmentPartyLiteral = Literal["freelancer", "client", "shared"]
CommitmentStatusLiteral = Literal["open", "completed", "cancelled"]
LinkTypeLiteral = Literal["document", "design", "repo", "reference", "other"]


# --- Workspace & User ---


class UserSummary(ORMModel):
    id: int
    email: str
    full_name: str
    is_local_default: bool = False


class WorkspaceMemberSummary(ORMModel):
    id: int
    user_id: int
    role: str
    user: UserSummary


class WorkspaceResponse(ORMModel):
    id: int
    name: str
    slug: str
    workspace_type: str
    members: List[WorkspaceMemberSummary] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    workspace_type: Optional[Literal["individual", "agency"]] = None


# --- Clients ---


class ClientCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    company_name: Optional[str] = Field(default=None, max_length=200)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=60)
    website: Optional[str] = Field(default=None, max_length=500)
    company_info: Optional[str] = Field(default=None, max_length=5000)
    contact_info: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=10000)


class ClientUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    company_name: Optional[str] = Field(default=None, max_length=200)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=60)
    website: Optional[str] = Field(default=None, max_length=500)
    company_info: Optional[str] = Field(default=None, max_length=5000)
    contact_info: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=10000)


class ClientSummary(ORMModel):
    id: int
    workspace_id: int
    name: str
    company_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    company_info: Optional[str] = None
    contact_info: Optional[str] = None
    notes: Optional[str] = None
    project_count: int = 0
    active_project_count: int = 0
    pending_feedback_count: int = 0
    created_at: datetime
    updated_at: datetime


# --- Milestones ---


class MilestoneCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    due_date: Optional[date] = None
    status: MilestoneStatusLiteral = "not_started"
    position: int = 0


class MilestoneUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    due_date: Optional[date] = None
    status: Optional[MilestoneStatusLiteral] = None
    position: Optional[int] = None


class MilestoneResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    title: str
    description: Optional[str] = None
    due_date: Optional[date] = None
    status: str
    position: int = 0
    task_count: int = 0
    completed_task_count: int = 0
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


# --- Tasks ---


class TaskCreate(BaseModel):
    project_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=250)
    description: Optional[str] = Field(default=None, max_length=5000)
    milestone_id: Optional[int] = None
    assignee_id: Optional[int] = None
    source_id: Optional[int] = None
    status: TaskStatusLiteral = "not_started"
    priority: PriorityLiteral = "medium"
    due_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=5000)
    position: int = 0


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=250)
    description: Optional[str] = Field(default=None, max_length=5000)
    milestone_id: Optional[int] = None
    assignee_id: Optional[int] = None
    status: Optional[TaskStatusLiteral] = None
    priority: Optional[PriorityLiteral] = None
    due_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=5000)
    position: Optional[int] = None


class TaskResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    project_name: Optional[str] = None
    client_name: Optional[str] = None
    milestone_id: Optional[int] = None
    milestone_title: Optional[str] = None
    assignee_id: Optional[int] = None
    assignee_name: Optional[str] = None
    source_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    status: str
    priority: str
    due_date: Optional[date] = None
    is_overdue: bool = False
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None
    origin_type: Optional[str] = None
    origin_quote: Optional[str] = None
    origin_speaker: Optional[str] = None
    origin_timestamp: Optional[str] = None
    why_created: Optional[str] = None
    position: int = 0
    created_at: datetime
    updated_at: datetime


# --- Client Feedback ---


class ClientFeedbackCreate(BaseModel):
    deliverable: Optional[str] = Field(default=None, max_length=200)
    description: str = Field(..., min_length=1, max_length=5000)
    date_received: Optional[date] = None
    status: FeedbackStatusLiteral = "new_feedback"
    response_notes: Optional[str] = Field(default=None, max_length=5000)
    action_required: bool = True
    approval_status: FeedbackApprovalLiteral = "pending"
    source_id: Optional[int] = None


class ClientFeedbackUpdate(BaseModel):
    deliverable: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, min_length=1, max_length=5000)
    date_received: Optional[date] = None
    status: Optional[FeedbackStatusLiteral] = None
    response_notes: Optional[str] = Field(default=None, max_length=5000)
    action_required: Optional[bool] = None
    approval_status: Optional[FeedbackApprovalLiteral] = None


class ClientFeedbackResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    project_name: Optional[str] = None
    deliverable: Optional[str] = None
    description: str
    date_received: date
    status: str
    response_notes: Optional[str] = None
    action_required: bool
    approval_status: str
    source_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# --- Decisions & Commitments ---


class CommitmentCreate(BaseModel):
    kind: CommitmentKindLiteral = "commitment"
    party: CommitmentPartyLiteral = "freelancer"
    title: str = Field(..., min_length=1, max_length=250)
    description: Optional[str] = Field(default=None, max_length=5000)
    due_date: Optional[date] = None
    status: CommitmentStatusLiteral = "open"
    source_id: Optional[int] = None
    requirement_id: Optional[int] = None


class CommitmentUpdate(BaseModel):
    kind: Optional[CommitmentKindLiteral] = None
    party: Optional[CommitmentPartyLiteral] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=250)
    description: Optional[str] = Field(default=None, max_length=5000)
    due_date: Optional[date] = None
    status: Optional[CommitmentStatusLiteral] = None


class CommitmentResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: int
    kind: str
    party: str
    title: str
    description: Optional[str] = None
    due_date: Optional[date] = None
    status: str
    source_id: Optional[int] = None
    requirement_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# --- Documents & Links ---


class ProjectLinkCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    url: str = Field(..., min_length=1, max_length=1000)
    link_type: LinkTypeLiteral = "document"
    description: Optional[str] = Field(default=None, max_length=2000)


class ProjectLinkUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    url: Optional[str] = Field(default=None, min_length=1, max_length=1000)
    link_type: Optional[LinkTypeLiteral] = None
    description: Optional[str] = Field(default=None, max_length=2000)


class ProjectLinkResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: Optional[int] = None
    client_id: Optional[int] = None
    title: str
    url: str
    link_type: str
    description: Optional[str] = None
    created_at: datetime


# --- Activity History ---


class ActivityEventResponse(ORMModel):
    id: int
    workspace_id: int
    project_id: Optional[int] = None
    client_id: Optional[int] = None
    entity_type: str
    entity_id: Optional[int] = None
    action: str
    summary: str
    details_json: Optional[str] = None
    actor_name: str
    created_at: datetime


# --- Client Detail (composite) ---


class ClientProjectItem(ORMModel):
    id: int
    name: str
    project_type: str
    status: str
    priority: str
    target_end_date: Optional[date] = None
    budget: Optional[Decimal] = None
    currency: str = "USD"
    task_count: int = 0
    completed_task_count: int = 0
    updated_at: datetime


class ClientRequirementSummary(ORMModel):
    id: int
    project_id: int
    project_name: str
    code: Optional[str] = None
    title: str
    status: str
    approval_status: str


class ClientDetail(ClientSummary):
    projects: List[ClientProjectItem] = Field(default_factory=list)
    links: List[ProjectLinkResponse] = Field(default_factory=list)
    feedback_items: List[ClientFeedbackResponse] = Field(default_factory=list)
    requirements: List[ClientRequirementSummary] = Field(default_factory=list)
    activity_events: List[ActivityEventResponse] = Field(default_factory=list)
