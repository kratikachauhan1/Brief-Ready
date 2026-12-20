from datetime import datetime
from typing import List, Optional

from app.schemas.common import ORMModel
from app.schemas.evidence import EvidenceResponse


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
    approval_status: str = "pending"
    is_missing_info: bool
    has_conflict: bool
    created_at: datetime
    updated_at: datetime
    evidence_references: List[EvidenceResponse] = []
