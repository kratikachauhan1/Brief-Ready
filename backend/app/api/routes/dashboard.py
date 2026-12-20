from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import DashboardStats
from app.services import project_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def read_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStats:
    """Return real aggregate metrics computed directly from SQLite tables."""
    return project_service.get_dashboard_stats(db)
