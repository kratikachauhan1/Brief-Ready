from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.services import sample_seed


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Safe fresh-install seeding: only inserts realistic starter records when
    # the workspace has zero clients AND zero projects. Never overwrites user data.
    if settings.seed_sample_data_on_empty:
        db = SessionLocal()
        try:
            sample_seed.seed_if_empty(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "BriefReady API — local-first client & project management, post-meeting "
        "Faster-Whisper transcription, and evidence-backed Gemini transcript analysis."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }
