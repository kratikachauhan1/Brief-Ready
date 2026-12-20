from datetime import datetime
from typing import Optional

from app.schemas.common import ORMModel


class ApprovalResponse(ORMModel):
    id: int
    project_id: int
    requirement_id: Optional[int]
    reviewer_name: str
    decision: str
    comment: Optional[str]
    created_at: datetime
