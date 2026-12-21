# BriefReady

**BriefReady** is a local-first client and project management workspace for freelancers and small agencies, built with **post-meeting local Faster-Whisper transcription**, optional **Google Gemini transcript analysis**, and a consent-first **Chrome Manifest V3 Google Meet recorder**.

Everything runs locally on each developer's machine — no paid cloud hosting, no Oracle Cloud, no Deepgram, and no live transcription streaming.

---

## Architecture & Local URLs

| Component | Stack | Local URL |
| --- | --- | --- |
| **Web App** | React 18, Vite 6, Tailwind CSS | `http://127.0.0.1:5173` |
| **Backend API** | FastAPI, SQLAlchemy 2.0, SQLite | `http://127.0.0.1:8000` (`http://127.0.0.1:8000/docs`) |
| **Transcription** | Local Faster-Whisper + CTranslate2 (pinned) | Background worker thread (after meeting ends) |
| **Extension Setup Guide** | Built-in Help page | `http://127.0.0.1:5173/help/extension` |
| **Chrome Extension** | Manifest V3 (`chrome-extension/`) | Downloadable ZIP on `/help/extension` |
| **AI Analysis (External)** | Google Gemini REST API | Optional — requires internet & `GEMINI_API_KEY` |

> **Important honesty note:** Audio capture, storage, and Faster-Whisper transcription run **100% locally** on your machine. **Gemini transcript analysis is an external API** that sends text transcripts (never raw audio) to Google when `GEMINI_API_KEY` is configured. If Gemini is unavailable or unconfigured, transcripts are preserved locally and can be analyzed later.

---

## Team Setup Guide (Windows — All 4 Developers)

### Option A: Automated One-Command Setup (Recommended)

```powershell
git clone <your-repo-url> Brief-ready
cd Brief-ready
.\setup.bat
```

`setup.bat` (running `setup.ps1`) automatically:
1. Creates `backend\.venv` and installs all pinned backend dependencies (**including `faster-whisper==1.2.1` and `ctranslate2==4.9.4`**).
2. Copies `backend\.env.example` → `backend\.env` and `frontend\.env.example` → `frontend\.env` *(only if missing — never overwrites existing `.env` files)*.
3. Installs frontend `node_modules`.
4. Initializes SQLite and safely seeds starter agency records **only if the database is empty** (`--if-empty`).
5. Checks available disk space, **downloads and verifies the pinned Faster-Whisper model (`small`)** into `backend\models\whisper` *(internet required once; gitignored — model weights are NOT stored in Git)*.

Start both servers together:
```powershell
.\start-dev.bat
```

### Option B: Manual Step-by-Step Commands

```powershell
# 1. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env

# 2. Frontend
cd ..\frontend
npm.cmd install
Copy-Item .env.example .env

# 3. Initialize DB (seeds 3 clients / 5 projects ONLY if empty)
cd ..
.\backend\.venv\Scripts\python.exe scripts\seed_sample_data.py --if-empty

# 4. Download & verify local Faster-Whisper model (cached in backend\models\whisper)
.\backend\.venv\Scripts\python.exe scripts\setup_whisper.py

# 5. Run backend (Terminal 1)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 6. Run frontend (Terminal 2)
cd frontend
npm.cmd run dev
```

---

## Faster-Whisper Model Configuration & Policy

- **Default model:** `small` (~465 MB download, good accuracy-to-speed balance on laptop CPUs).
- **Default device:** `WHISPER_DEVICE=auto` (uses `cuda` + `float16` automatically if an NVIDIA GPU is detected, otherwise `cpu` + `int8`).
- **Persistent local cache:** `backend/models/whisper/` (override with `WHISPER_MODEL_DIR`).
- **Never committed to Git:** `backend/models/`, `models/`, `*.bin`, `*.onnx`, and `backend/recordings/` are all in `.gitignore`.
- **Automatic bootstrap:** If you skip model download during setup (`.\setup.bat -SkipModelDownload`), the backend checks disk space and downloads the model automatically on the first transcription or when you click **Download Model** in **Settings**.
- **No ffmpeg needed for extension `.wav` recordings:** Stereo 16 kHz PCM16 `.wav` files are split into Channel 0 (Client) and Channel 1 (You) using Python's stdlib `wave` module.

---

## Chrome Extension Setup

1. Open `http://127.0.0.1:5173/help/extension` and click **Download ZIP** (or load `chrome-extension/` directly).
2. Extract the ZIP so `manifest.json` sits directly inside the extracted folder.
3. Open `chrome://extensions`, enable **Developer mode**, click **Load unpacked**, and pick that folder.
4. Pin **BriefReady** to your Chrome toolbar.
5. In BriefReady, open **Meetings → Pair Extension**, generate a 6-character code, and connect inside the popup.
6. Click **Mic Setup** once to grant microphone permission and select your physical microphone.

To rebuild the release ZIP and SHA-256 checksum:
```powershell
.\backend\.venv\Scripts\python.exe scripts\build_extension_zip.py
```

---

## Environment Variables (Each Developer Configures Individually)

Never commit `.env`, `*.db`, `*.bak`, `backend/recordings/`, or `backend/models/`.

| Variable | Required? | Purpose |
| --- | --- | --- |
| `WHISPER_MODEL` | No (default `small`) | `tiny`, `base`, `small`, `medium`, or `large-v3` |
| `WHISPER_DEVICE` | No (default `auto`) | `auto`, `cpu`, or `cuda` |
| `WHISPER_COMPUTE_TYPE` | No (default `int8`) | `int8` (CPU) or `float16` (GPU) |
| `SEED_SAMPLE_DATA_ON_EMPTY` | No (default `true`) | Seeds starter clients/projects only when DB is empty |
| `GEMINI_API_KEY` | Optional | Enables Gemini suggestion extraction from text transcripts |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Optional | Enables Google Calendar Meet link scheduling |

---

## Testing & Verification

```powershell
# Backend test suite (isolated temp SQLite database)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build
cd frontend
npm.cmd run build

# Rebuild & verify extension ZIP
.\backend\.venv\Scripts\python.exe scripts\build_extension_zip.py
```

---

## Troubleshooting

- **Backend won't start / venv missing:** Run `.\setup.bat` from the repo root.
- **Model download failed:** Check internet access & free disk space (`>=1.5 GB`), then retry in **Settings → Local Faster-Whisper Model** or run `scripts\setup_whisper.py`.
- **Upload failed after stopping a Meet recording:** Chunks stay buffered in Chrome IndexedDB — start the backend on port `8000` and click **Retry Upload** in the extension popup.
- **Gemini analysis skipped:** Add `GEMINI_API_KEY` to `backend/.env` and restart the backend; saved transcripts remain intact and can be re-analyzed anytime.
