from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    database: str
    timestamp: datetime


class DashboardStats(BaseModel):
    total_projects: int
    total_sources: int
    requirements_extracted: int
    missing_information: int
    conflicts_detected: int
    pending_approvals: int


class MessageResponse(BaseModel):
    message: str
    id: Optional[int] = None


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
