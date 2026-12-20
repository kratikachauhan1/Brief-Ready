from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.approval import ApprovalResponse
from app.schemas.common import ORMModel
from app.schemas.requirement import RequirementResponse


class RequirementUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=250)
    description: Optional[str] = Field(default=None, min_length=1)
    category: Optional[str] = Field(default=None, max_length=50)
    priority: Optional[str] = Field(default=None, max_length=30)
    status: Optional[Literal["STATED", "UNCLEAR", "MISSING", "CONFLICT"]] = None
    actor_type: Optional[
        Literal["client_request", "developer_commitment", "shared_constraint", "unspecified"]
    ] = None
    polarity: Optional[
        Literal["requirement", "exclusion", "negation", "correction"]
    ] = None
    checklist_field: Optional[str] = Field(default=None, max_length=120)
    explanation: Optional[str] = None
    note: Optional[str] = Field(default=None, max_length=1000)
    changed_by: str = Field(default="reviewer", max_length=120)


class ConflictResolutionRequest(BaseModel):
    resolved_description: str = Field(..., min_length=1)
    resolution_note: str = Field(..., min_length=1, max_length=2000)
    new_status: Literal["STATED", "UNCLEAR"] = "STATED"
    resolved_by: str = Field(default="reviewer", max_length=120)


class RequirementApprovalRequest(BaseModel):
    decision: Literal["approved", "rejected", "pending"]
    reviewer_name: str = Field(default="Reviewer", min_length=1, max_length=150)
    comment: Optional[str] = Field(default=None, max_length=1000)


class ChecklistItem(BaseModel):
    field: str = Field(..., min_length=1, max_length=120)
    enabled: bool = True
    required: bool = True


class ChecklistCoverageItem(BaseModel):
    field: str
    enabled: bool
    required: bool
    coverage_status: Literal["COVERED", "UNCLEAR", "CONFLICT", "MISSING", "DISABLED"]
    linked_requirement_ids: List[int] = Field(default_factory=list)


class ProjectChecklistResponse(BaseModel):
    project_id: int
    project_type: str
    items: List[ChecklistCoverageItem]


class ProjectChecklistUpdateRequest(BaseModel):
    items: List[ChecklistItem]


class ClientQuestionResponse(ORMModel):
    id: int
    project_id: int
    requirement_id: Optional[int]
    checklist_field: Optional[str]
    question_text: str
    rationale: Optional[str]
    answer_text: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime


class ClientQuestionCreateRequest(BaseModel):
    requirement_id: Optional[int] = None
    checklist_field: Optional[str] = Field(default=None, max_length=120)
    question_text: str = Field(..., min_length=1)
    rationale: Optional[str] = None


class ClientQuestionUpdateRequest(BaseModel):
    question_text: Optional[str] = Field(default=None, min_length=1)
    rationale: Optional[str] = None
    answer_text: Optional[str] = None
    status: Optional[Literal["open", "answered", "dismissed"]] = None


class ProjectBriefUpdateRequest(BaseModel):
    project_overview: Optional[str] = None
    client_objectives: Optional[str] = None
    delivery_timeline: Optional[str] = None
    additional_notes: Optional[str] = None


class ProjectBriefApprovalRequest(BaseModel):
    reviewer_name: str = Field(..., min_length=1, max_length=150)
    decision: Literal["approved", "in_review", "draft"] = "approved"
    comment: Optional[str] = Field(default=None, max_length=1000)


class BriefEvidenceItem(BaseModel):
    requirement_code: Optional[str]
    requirement_title: str
    excerpt: str
    speaker: Optional[str]
    timestamp_label: Optional[str]
    is_verified: bool


class ProjectBriefResponse(BaseModel):
    project_id: int
    project_name: str
    project_type: str
    project_overview: str
    client_objectives: str
    delivery_timeline: str
    additional_notes: str
    approval_status: str
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    updated_at: Optional[datetime]
    confirmed_requirements: List[RequirementResponse] = Field(default_factory=list)
    unclear_requirements: List[RequirementResponse] = Field(default_factory=list)
    missing_information: List[RequirementResponse] = Field(default_factory=list)
    conflicts: List[RequirementResponse] = Field(default_factory=list)
    explicit_exclusions: List[RequirementResponse] = Field(default_factory=list)
    developer_commitments: List[RequirementResponse] = Field(default_factory=list)
    open_questions: List[ClientQuestionResponse] = Field(default_factory=list)
    evidence_references: List[BriefEvidenceItem] = Field(default_factory=list)
    approvals: List[ApprovalResponse] = Field(default_factory=list)
