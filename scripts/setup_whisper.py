"""Bootstrap the local Faster-Whisper model into backend/models/whisper (gitignored).

Checks disk space, downloads the pinned model once (requires internet on first run),
and verifies it loads cleanly on the detected device (CPU int8 default; CUDA optional).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import whisper_bootstrap


def main() -> None:
    st = whisper_bootstrap.get_model_status()
    print(f"Model: {st['model_name']} (~{st['estimated_size_mb']} MB)")
    print(f"Cache dir: {st['model_dir']}")
    print(f"Device: {st['device']} ({st['compute_type']})")
    print(f"Free disk: {st['free_disk_mb']} MB")
    if not st["faster_whisper_installed"]:
        print("ERROR: faster-whisper is not installed. Run: pip install -r backend/requirements.txt")
        sys.exit(1)
    path = whisper_bootstrap.ensure_model_ready(verify_load=True)
    print(f"SUCCESS: Model cached and verified at {path}")


if __name__ == "__main__":
    main()
