"""Build a clean, audited production ZIP of the BriefReady Chrome Extension
and write version + SHA-256 checksum metadata for the /extension download page.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT_DIR = ROOT / "chrome-extension"
OUT_DIR = ROOT / "frontend" / "public" / "downloads"

# Explicit allow-list of production MV3 files — guarantees zero secrets,
# zero node_modules, zero store-assets, and zero dev documentation enter the ZIP.
INCLUDE_FILES = [
    "manifest.json",
    "background.js",
    "offscreen.html",
    "offscreen.js",
    "dual-channel-worklet.js",
    "popup.html",
    "popup.css",
    "popup.js",
    "permission.html",
    "permission.js",
    "icons/icon16.png",
    "icons/icon32.png",
    "icons/icon48.png",
    "icons/icon128.png",
]


def main() -> None:
    manifest = json.loads((EXT_DIR / "manifest.json").read_text(encoding="utf-8"))
    version = manifest["version"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    zip_name = f"briefready-extension-v{version}.zip"
    zip_path = OUT_DIR / zip_name

    # Verify every listed file exists before zipping
    missing = [rel for rel in INCLUDE_FILES if not (EXT_DIR / rel).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing extension files: {missing}")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in INCLUDE_FILES:
            src = EXT_DIR / rel
            zf.write(src, arcname=rel)

    raw_bytes = zip_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    meta = {
        "name": manifest["name"],
        "version": version,
        "manifest_version": manifest["manifest_version"],
        "filename": zip_name,
        "download_url": f"/downloads/{zip_name}",
        "size_bytes": len(raw_bytes),
        "size_kb": round(len(raw_bytes) / 1024, 1),
        "sha256": sha256,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "included_files": INCLUDE_FILES,
        "chrome_web_store_status": "not_published_yet",
    }
    meta_path = OUT_DIR / "briefready-extension-meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Sanity-verify extracted manifest sits directly at ZIP root
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        assert "manifest.json" in names, "manifest.json must be at ZIP root"
        for n in names:
            assert "node_modules" not in n and ".env" not in n and "store-assets" not in n

    print(f"Built {zip_path} ({meta['size_kb']} KB)")
    print(f"SHA-256: {sha256}")
    print(f"Files: {len(INCLUDE_FILES)}")


if __name__ == "__main__":
    main()
