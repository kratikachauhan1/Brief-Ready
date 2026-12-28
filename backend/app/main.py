from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.services import sample_seed, workspace_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Always bootstrap default user & workspace before handling HTTP requests
    db = SessionLocal()
    try:
        workspace_service.ensure_default_user_and_workspace(db)
        # Safe fresh-install seeding: only inserts realistic starter records when
        # the workspace has zero clients AND zero projects. Never overwrites user data.
        if settings.seed_sample_data_on_empty:
            sample_seed.seed_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "BriefReady API — client & project management, post-meeting "
        "Groq Whisper API transcription (whisper-large-v3), and evidence-backed Gemini transcript analysis."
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

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/")
def root():
    if (FRONTEND_DIST / "index.html").is_file():
        return FileResponse(FRONTEND_DIST / "index.html")
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }


if FRONTEND_DIST.is_dir():
    @app.get("/{path:path}", include_in_schema=False)
    def frontend_page(path: str):
        from fastapi import HTTPException

        if path.startswith("api/"):
            raise HTTPException(status_code=404)
        candidate = (FRONTEND_DIST / path).resolve()
        if candidate.is_relative_to(FRONTEND_DIST.resolve()) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
