import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


def _parse_origins(raw: str) -> List[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "BriefReady API"))
    app_version: str = "0.2.0"
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'briefready.db').as_posix()}"
        )
    )
    cors_origins: List[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            )
        )
    )
    frontend_url: str = field(
        default_factory=lambda: os.getenv("FRONTEND_URL", "http://127.0.0.1:5173").rstrip("/")
    )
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
    google_redirect_uri: str = field(
        default_factory=lambda: os.getenv(
            "GOOGLE_REDIRECT_URI",
            "http://127.0.0.1:8000/api/integrations/google-meet/callback",
        ).strip()
    )
    stt_provider: str = field(
        default_factory=lambda: os.getenv("STT_PROVIDER", "faster-whisper").strip().lower()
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
        default_factory=lambda: int(os.getenv("WHISPER_MIN_DISK_MB", "1500"))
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
