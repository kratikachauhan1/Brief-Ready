from typing import List, Literal, Optional

from pydantic import BaseModel, Field

RequirementStatusLiteral = Literal["STATED", "UNCLEAR", "MISSING", "CONFLICT"]
ActorTypeLiteral = Literal[
    "client_request",
    "developer_commitment",
    "shared_constraint",
    "unspecified",
]
PolarityLiteral = Literal["requirement", "exclusion", "negation", "correction"]


class ExtractedRequirementItem(BaseModel):
    requirement_id: str = Field(..., min_length=1, max_length=40)
    title: str = Field(..., min_length=1, max_length=250)
    description: str = Field(..., min_length=1)
    category: str = Field(default="functional", max_length=50)
    priority: str = Field(default="medium", max_length=30)
    status: RequirementStatusLiteral
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    explanation: str = Field(..., min_length=1)
    actor_type: ActorTypeLiteral = "client_request"
    polarity: PolarityLiteral = "requirement"
    checklist_field: Optional[str] = Field(default=None, max_length=120)
    previous_statement: Optional[str] = Field(
        default=None,
        description="Earlier statement superseded by a later correction or involved in a conflict",
    )
    exact_quotation: Optional[str] = Field(
        default=None,
        description="Verbatim quotation from the source text; null or 'N/A' for MISSING checklist items",
    )
    speaker: Optional[str] = Field(default=None, max_length=150)
    timestamp: Optional[str] = Field(default=None, max_length=50)


class GeminiExtractionOutput(BaseModel):
    requirements: List[ExtractedRequirementItem] = Field(default_factory=list)


class AnalysisResultSummary(BaseModel):
    status: Literal["completed", "skipped", "failed"]
    model: Optional[str] = None
    extracted_count: int = 0
    verified_evidence_count: int = 0
    unverified_evidence_count: int = 0
    message: str
