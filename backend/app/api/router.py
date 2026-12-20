from fastapi import APIRouter

from app.api.routes import dashboard, google_meet, health, projects, review

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(projects.router)
api_router.include_router(review.router)
api_router.include_router(google_meet.router)
