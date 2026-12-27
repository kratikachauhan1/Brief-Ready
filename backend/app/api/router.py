from fastapi import APIRouter

from app.api.routes import (
    audio,
    clients,
    dashboard,
    google_meet,
    health,
    intelligence,
    live,
    meetings,
    pm,
    projects,
    review,
    transcripts,
    whatsapp,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(clients.router)
api_router.include_router(projects.router)
api_router.include_router(pm.router)
api_router.include_router(meetings.router)
api_router.include_router(live.router)
api_router.include_router(review.router)
api_router.include_router(google_meet.router)
api_router.include_router(transcripts.router)
api_router.include_router(audio.router)
api_router.include_router(whatsapp.router)
api_router.include_router(intelligence.router)
