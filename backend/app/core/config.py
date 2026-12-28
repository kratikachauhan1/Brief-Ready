import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


def _parse_origins(raw: str) -> List[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _normalize_database_url(raw: str) -> str:
    url = raw.strip()
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def _default_frontend_url() -> str:
    explicit = os.getenv("FRONTEND_URL", "").strip()
    if explicit:
        return explicit.rstrip("/")
    render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if render_url:
        return render_url.rstrip("/")
    return "http://127.0.0.1:5173"


def _default_google_redirect_uri() -> str:
    explicit = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
    if explicit:
        return explicit
    render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if render_url:
        return f"{render_url.rstrip('/')}/api/integrations/google-meet/callback"
    return "http://127.0.0.1:8000/api/integrations/google-meet/callback"


def _default_cors_origins() -> List[str]:
    origins = _parse_origins(
        os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
    )
    for extra in (_default_frontend_url(), os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")):
        if extra and extra not in origins:
            origins.append(extra)
    return origins


def _default_local_whisper_enabled() -> bool:
    explicit = os.getenv("LOCAL_WHISPER_ENABLED", "").strip().lower()
    if explicit in {"1", "true", "yes", "on"}:
        return True
    if explicit in {"0", "false", "no", "off"}:
        return False
    # Disable local Faster-Whisper model downloads automatically in cloud deployments (e.g., Render).
    is_render = os.getenv("RENDER", "").strip().lower() in {"1", "true", "yes"}
    is_prod = os.getenv("APP_ENV", "development").strip().lower() == "production"
    return not (is_render or is_prod)


@dataclass(frozen=True)
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "BriefReady API"))
    app_version: str = "0.2.0"
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    database_url: str = field(
        default_factory=lambda: _normalize_database_url(
            os.getenv(
                "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'briefready.db').as_posix()}"
            )
        )
    )
    cors_origins: List[str] = field(default_factory=_default_cors_origins)
    frontend_url: str = field(default_factory=_default_frontend_url)
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    )
    google_client_id: str = field(
        default_factory=lambda: os.getenv("GOOGLE_CLIENT_ID", "").strip()
    )
    google_client_secret: str = field(
        default_factory=lambda: os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    )
    google_redirect_uri: str = field(default_factory=_default_google_redirect_uri)
    local_whisper_enabled: bool = field(default_factory=_default_local_whisper_enabled)
    stt_provider: str = field(
        default_factory=lambda: os.getenv("STT_PROVIDER", "groq").strip().lower()
    )
    groq_api_key: str = field(default_factory=lambda: os.getenv("GROQ_API_KEY", "").strip())
    groq_whisper_model: str = field(
        default_factory=lambda: os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3").strip()
        or "whisper-large-v3"
    )
    groq_api_base_url: str = field(
        default_factory=lambda: os.getenv("GROQ_API_BASE_URL", "https://api.groq.com/openai/v1")
        .strip()
        .rstrip("/")
        or "https://api.groq.com/openai/v1"
    )
    groq_language: str = field(
        default_factory=lambda: os.getenv("GROQ_LANGUAGE", "").strip()
    )
    groq_max_file_mb: float = field(
        default_factory=lambda: float(os.getenv("GROQ_MAX_FILE_MB", "20"))
    )
    groq_chunk_seconds: int = field(
        default_factory=lambda: int(os.getenv("GROQ_CHUNK_SECONDS", "600"))
    )
    groq_chunk_overlap_seconds: float = field(
        default_factory=lambda: float(os.getenv("GROQ_CHUNK_OVERLAP_SECONDS", "2.0"))
    )
    groq_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("GROQ_TIMEOUT_SECONDS", "120"))
    )
    groq_max_retries: int = field(
        default_factory=lambda: int(os.getenv("GROQ_MAX_RETRIES", "3"))
    )
    whisper_model: str = field(
        default_factory=lambda: os.getenv("WHISPER_MODEL", "small").strip()
    )
    whisper_device: str = field(
        default_factory=lambda: os.getenv("WHISPER_DEVICE", "auto").strip().lower()
    )
    whisper_compute_type: str = field(
        default_factory=lambda: os.getenv("WHISPER_COMPUTE_TYPE", "int8").strip()
    )
    whisper_language: str = field(
        default_factory=lambda: os.getenv("WHISPER_LANGUAGE", "").strip()
    )
    whisper_model_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("WHISPER_MODEL_DIR", str(BASE_DIR / "models" / "whisper"))
        )
    )
    whisper_min_disk_mb: int = field(
        default_factory=lambda: int(os.getenv("WHISPER_MIN_DISK_MB", "700"))
    )
    seed_sample_data_on_empty: bool = field(
        default_factory=lambda: os.getenv("SEED_SAMPLE_DATA_ON_EMPTY", "true").strip().lower()
        in {"1", "true", "yes", "on"}
    )
    recordings_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("RECORDINGS_DIR", str(BASE_DIR / "recordings"))
        )
    )
    max_recording_upload_mb: int = field(
        default_factory=lambda: int(os.getenv("MAX_RECORDING_UPLOAD_MB", "500"))
    )
    stt_max_minutes_per_meeting: int = field(
        default_factory=lambda: int(os.getenv("STT_MAX_MINUTES_PER_MEETING", "120"))
    )


settings = Settings()
