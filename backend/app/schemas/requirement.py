from datetime import datetime
from typing import List, Optional

from app.schemas.common import ORMModel
from app.schemas.evidence import EvidenceResponse


class RequirementHistoryResponse(ORMModel):
    id: int
    requirement_id: int
    change_type: str
    previous_status: Optional[str]
    new_status: Optional[str]
    previous_description: Optional[str]
    new_description: Optional[str]
    note: Optional[str]
    changed_by: str
    created_at: datetime


class RequirementResponse(ORMModel):
    id: int
    project_id: int
    source_id: Optional[int] = None
    code: Optional[str]
    title: str
    description: str
    category: str
    priority: str
    status: str
    confidence_score: Optional[float] = None
    explanation: Optional[str] = None
    actor_type: str = "client_request"
    polarity: str = "requirement"
    checklist_field: Optional[str] = None
    previous_statement: Optional[str] = None
    conflict_resolution_note: Optional[str] = None
    conflict_resolved: bool = False
    approval_status: str = "pending"
    is_missing_info: bool
    has_conflict: bool
    created_at: datetime
    updated_at: datetime
    evidence_references: List[EvidenceResponse] = []
    history_entries: List[RequirementHistoryResponse] = []
