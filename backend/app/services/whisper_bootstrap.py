from __future__ import annotations

import importlib.util
import json
import logging
import os
import shutil
import threading
from pathlib import Path
from typing import Dict, Optional, Tuple

# Avoid hf-xet stalls on Windows unauthenticated downloads (reliable standard HTTPS).
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from app.core.config import settings
from app.db.base import utc_now

logger = logging.getLogger(__name__)

_bootstrap_lock = threading.RLock()
_download_thread: Optional[threading.Thread] = None

# Approximate download sizes (MB) for honest disk checks & UI display
MODEL_SIZE_HINTS_MB: Dict[str, int] = {
    "tiny": 75,
    "base": 145,
    "small": 465,
    "medium": 1530,
    "large-v3": 3090,
}

_status_state: Dict[str, object] = {
    "status": "unknown",  # not_installed | not_downloaded | checking | downloading | verifying | ready | failed
    "message": "",
    "error": None,
    "updated_at": None,
}


def is_faster_whisper_installed() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def detect_compute_device(preferred: str = "auto") -> Tuple[str, str]:
    """Resolve device & compute type cleanly (CPU int8 default; CUDA float16 if available)."""
    pref = (preferred or "auto").strip().lower()
    if pref == "cpu":
        return "cpu", settings.whisper_compute_type or "int8"

    if pref in {"cuda", "auto"}:
        if importlib.util.find_spec("ctranslate2") is not None:
            try:
                import ctranslate2  # type: ignore[import-not-found]

                if ctranslate2.get_cuda_device_count() > 0:
                    return "cuda", "float16"
            except Exception:
                pass
        if pref == "cuda":
            logger.warning("WHISPER_DEVICE=cuda requested, but no CUDA GPU detected; falling back to CPU int8.")
    return "cpu", settings.whisper_compute_type or "int8"


def get_model_cache_dir() -> Path:
    d = settings.whisper_model_dir
    d.mkdir(parents=True, exist_ok=True)
    return d


def _status_file() -> Path:
    return get_model_cache_dir() / ".model_status.json"


def _write_status(status: str, message: str = "", error: Optional[str] = None, model_path: Optional[str] = None) -> dict:
    with _bootstrap_lock:
        payload = {
            "status": status,
            "message": message,
            "error": error,
            "model_path": model_path,
            "updated_at": utc_now().isoformat(),
        }
        _status_state.update(payload)
        try:
            _status_file().write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass
        return payload


def check_disk_space_mb(target_dir: Optional[Path] = None) -> float:
    path = target_dir or get_model_cache_dir()
    usage = shutil.disk_usage(path)
    return round(usage.free / (1024 * 1024), 1)


def find_cached_model_path(model_name: Optional[str] = None) -> Optional[Path]:
    """Return local cached model directory if model.bin exists and is non-empty."""
    name = (model_name or settings.whisper_model).strip()
    cache_dir = get_model_cache_dir()
    direct = cache_dir / name
    if (direct / "model.bin").is_file() and (direct / "model.bin").stat().st_size > 1_000_000:
        return direct

    # Hugging Face Hub cache layout created by faster_whisper.download_model(..., cache_dir=...)
    hub_slug = f"models--Systran--faster-whisper-{name}"
    hub_dir = cache_dir / hub_slug / "snapshots"
    if hub_dir.is_dir():
        for snap in sorted(hub_dir.iterdir(), reverse=True):
            model_bin = snap / "model.bin"
            if model_bin.is_file() and model_bin.stat().st_size > 1_000_000:
                return snap
    return None


def get_model_status() -> dict:
    """Return live, honest status of the local Faster-Whisper package & cached model."""
    if not settings.local_whisper_enabled:
        return {
            "faster_whisper_installed": is_faster_whisper_installed(),
            "model_name": settings.whisper_model,
            "estimated_size_mb": MODEL_SIZE_HINTS_MB.get(settings.whisper_model, 500),
            "model_dir": str(settings.whisper_model_dir),
            "model_cached": False,
            "model_path": None,
            "device": "disabled",
            "compute_type": "cloud",
            "free_disk_mb": 0.0,
            "min_disk_mb": settings.whisper_min_disk_mb,
            "status": "disabled_on_cloud",
            "message": (
                "Local Faster-Whisper is disabled on this hosted deployment. "
                "All other features work normally — use Manual Transcript Import "
                "(.txt, .docx, .vtt, or pasted text) or Google Meet Import with Gemini AI analysis."
            ),
            "error": None,
            "requires_internet_on_first_download": False,
            "updated_at": utc_now().isoformat(),
        }

    installed = is_faster_whisper_installed()
    model_name = settings.whisper_model
    cache_dir = get_model_cache_dir()
    free_mb = check_disk_space_mb(cache_dir)
    device, compute_type = detect_compute_device(settings.whisper_device)
    cached_path = find_cached_model_path(model_name)

    with _bootstrap_lock:
        active_status = str(_status_state.get("status") or "unknown")
        active_msg = str(_status_state.get("message") or "")
        active_err = _status_state.get("error")
        updated_at = _status_state.get("updated_at")

    if not installed:
        return {
            "faster_whisper_installed": False,
            "model_name": model_name,
            "estimated_size_mb": MODEL_SIZE_HINTS_MB.get(model_name, 500),
            "model_dir": str(cache_dir),
            "model_cached": False,
            "model_path": None,
            "device": device,
            "compute_type": compute_type,
            "free_disk_mb": free_mb,
            "min_disk_mb": settings.whisper_min_disk_mb,
            "status": "not_installed",
            "message": "faster-whisper is not installed in backend/.venv. Run setup.bat or pip install -r backend/requirements.txt.",
            "error": active_err,
            "requires_internet_on_first_download": True,
            "updated_at": updated_at,
        }

    if active_status in {"checking", "downloading", "verifying"}:
        status = active_status
        message = active_msg or "Preparing Faster-Whisper model..."
    elif cached_path is not None:
        status = "ready"
        message = f"Model '{model_name}' cached locally and ready ({device} / {compute_type})."
        active_err = None
    elif active_status == "failed":
        status = "failed"
        message = active_msg or "Model download failed — retry available."
    else:
        status = "not_downloaded"
        message = (
            f"Model '{model_name}' (~{MODEL_SIZE_HINTS_MB.get(model_name, 500)} MB) "
            "will download automatically on first setup or transcription (internet required once)."
        )

    return {
        "faster_whisper_installed": True,
        "model_name": model_name,
        "estimated_size_mb": MODEL_SIZE_HINTS_MB.get(model_name, 500),
        "model_dir": str(cache_dir),
        "model_cached": cached_path is not None,
        "model_path": str(cached_path) if cached_path else None,
        "device": device,
        "compute_type": compute_type,
        "free_disk_mb": free_mb,
        "min_disk_mb": settings.whisper_min_disk_mb,
        "status": status,
        "message": message,
        "error": active_err,
        "requires_internet_on_first_download": not (cached_path is not None),
        "updated_at": updated_at,
    }


def ensure_model_ready(*, verify_load: bool = True, model_name: Optional[str] = None) -> Path:
    """Deterministically ensure the pinned Faster-Whisper model is downloaded & verified locally.

    Checks disk space before downloading, caches in backend/models/whisper (gitignored),
    never re-downloads when already cached, and verifies usability.
    """
    if not settings.local_whisper_enabled:
        msg = (
            "Local Faster-Whisper is disabled in cloud deployment. "
            "Use Manual Transcript Import or Google Meet Import instead."
        )
        _write_status("disabled_on_cloud", msg, None)
        raise RuntimeError(msg)

    if not is_faster_whisper_installed():
        msg = (
            "faster-whisper is not installed in backend/.venv. "
            "Run setup.bat or `pip install -r backend/requirements.txt` first."
        )
        _write_status("not_installed", msg, msg)
        raise RuntimeError(msg)

    target_model = (model_name or settings.whisper_model).strip()
    cache_dir = get_model_cache_dir()
    cached = find_cached_model_path(target_model)
    device, compute_type = detect_compute_device(settings.whisper_device)

    if cached is not None:
        if verify_load:
            _write_status("verifying", f"Verifying cached model '{target_model}'...", model_path=str(cached))
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]

            WhisperModel(str(cached), device=device, compute_type=compute_type)
        _write_status(
            "ready",
            f"Model '{target_model}' is cached and verified ({device} / {compute_type}).",
            model_path=str(cached),
        )
        return cached

    # Ensure enough free disk space for the model (~1.4x model size) before downloading
    _write_status("checking", f"Checking disk space for model '{target_model}'...")
    free_mb = check_disk_space_mb(cache_dir)
    required_mb = max(settings.whisper_min_disk_mb, int(MODEL_SIZE_HINTS_MB.get(target_model, 500) * 1.4))
    if free_mb < required_mb:
        err = (
            f"Insufficient disk space in {cache_dir}: {free_mb:.0f} MB free, "
            f"need at least {required_mb} MB to safely download '{target_model}'."
        )
        _write_status("failed", err, err)
        raise RuntimeError(err)

    try:
        _write_status(
            "downloading",
            f"Downloading Faster-Whisper '{target_model}' (~{MODEL_SIZE_HINTS_MB.get(target_model, 500)} MB) into {cache_dir}...",
        )
        from faster_whisper import WhisperModel, download_model  # type: ignore[import-not-found]

        target_dir = cache_dir / target_model
        target_dir.mkdir(parents=True, exist_ok=True)
        downloaded_path = Path(
            download_model(target_model, output_dir=str(target_dir))
        )
        if not (downloaded_path / "model.bin").is_file():
            raise RuntimeError(f"Download completed but model.bin was not found in {downloaded_path}.")

        if verify_load:
            _write_status("verifying", f"Verifying '{target_model}' loads cleanly on {device} ({compute_type})...")
            WhisperModel(str(downloaded_path), device=device, compute_type=compute_type)

        _write_status(
            "ready",
            f"Model '{target_model}' downloaded and verified ({device} / {compute_type}).",
            model_path=str(downloaded_path),
        )
        return downloaded_path
    except Exception as exc:
        err = (
            f"Failed to download or initialize Faster-Whisper model '{target_model}': {exc}. "
            "Check your internet connection and retry."
        )
        logger.exception(err)
        _write_status("failed", err, err)
        raise RuntimeError(err) from exc


def start_background_prepare(verify_load: bool = True) -> dict:
    """Start model download & verification in a background thread so HTTP requests never block."""
    if not settings.local_whisper_enabled:
        return get_model_status()
    global _download_thread
    with _bootstrap_lock:
        if _download_thread and _download_thread.is_alive():
            return get_model_status()

        def _worker():
            try:
                ensure_model_ready(verify_load=verify_load)
            except Exception:
                pass

        _write_status("checking", "Starting model initialization...")
        _download_thread = threading.Thread(
            target=_worker,
            name="whisper-model-bootstrap",
            daemon=True,
        )
        _download_thread.start()
    return get_model_status()
