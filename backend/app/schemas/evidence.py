from datetime import datetime
from typing import Optional

from app.schemas.common import ORMModel


class EvidenceResponse(ORMModel):
    id: int
    requirement_id: int
    source_id: int
    excerpt: str
    speaker: Optional[str]
    timestamp_label: Optional[str]
    start_offset: Optional[int]
    end_offset: Optional[int]
    created_at: datetime
