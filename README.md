# BriefReady

**BriefReady** is a local-first client & project intelligence workspace for freelancers and small agencies. It combines **client & project management**, **post-meeting local Faster-Whisper transcription**, a consent-first **Chrome Manifest V3 Google Meet recorder**, optional **Google Gemini evidence-backed requirement extraction**, **human-in-the-loop brief review & PDF export**, and **Render Docker deployment**.

---

## Key Features

- **Workspace & Project Management:** Manage clients, projects, tasks, deadlines, and meeting history with automatic starter data seeding on empty databases (`SEED_SAMPLE_DATA_ON_EMPTY`).
- **Multiple Transcript Sources:**
  - **Chrome Extension + Faster-Whisper:** Record Google Meet calls locally via the Manifest V3 extension (`chrome-extension/`), split stereo `.wav` channels (Client vs. You), and transcribe offline post-meeting using `faster-whisper` + `ctranslate2`.
  - **Google Meet & Calendar OAuth 2.0:** Connect a Google Workspace account to view Calendar events with Meet links and import post-meeting transcripts.
  - **Manual Conversation Input:** Paste emails, chat logs, or discovery call notes directly into any project.
- **Evidence-Backed AI Requirement Extraction (Optional Gemini):** Extracts atomic requirements classified into `STATED`, `UNCLEAR`, `MISSING`, and `CONFLICT`, detects negations/exclusions/corrections, separates developer commitments from client requests, and verifies verbatim quotations against source text.
- **Human Review, Checklists, Questions & PDF Briefs:**
  - Group and edit requirements, resolve conflicts (preserving revision history), and approve individual items.
  - Track project-type checklists (including the 15-field E-commerce checklist).
  - Generate, edit, and copy client clarification questions for missing/unclear items.
  - Build an editable Project Brief from human-approved scope, record final sign-off, and export to **PDF** (`fpdf2`).
- **Single-URL Production Serving:** Root `Dockerfile` builds the React app and serves `frontend/dist` directly from FastAPI for Render or container deployments.

---

## Architecture & Local URLs

| Component | Stack | Local URL / Location |
| --- | --- | --- |
| **Web App** | React 18, Vite 6, Tailwind CSS, Lucide React | `http://127.0.0.1:5173` |
| **Backend API** | FastAPI, SQLAlchemy 2.0, SQLite, `fpdf2` | `http://127.0.0.1:8000` (`http://127.0.0.1:8000/docs`) |
| **Transcription** | Local Faster-Whisper + CTranslate2 | Background worker thread (post-meeting) |
| **Chrome Extension** | Manifest V3 (`chrome-extension/`) | Downloadable ZIP at `http://127.0.0.1:5173/help/extension` |
| **AI Analysis (External)** | Google Gemini REST API | Optional — requires internet & `GEMINI_API_KEY` |
| **Deployment** | Multi-stage `Dockerfile` + FastAPI static serving | See [docs/ONLINE_DEPLOYMENT.md](docs/ONLINE_DEPLOYMENT.md) |

> **Privacy & Honesty Note:** Audio capture, storage, and Faster-Whisper transcription run **100% locally** on your machine. **Gemini transcript analysis is an external API** that sends text transcripts (never raw audio) to Google when `GEMINI_API_KEY` is configured. If Gemini is unavailable or unconfigured, transcripts are preserved locally and can be analyzed later.

---

## Repository Structure

```text
Brief-Ready/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # clients, dashboard, google_meet, health, live, meetings, pm, projects, review, transcripts
│   │   ├── core/             # Environment configuration (config.py)
│   │   ├── db/               # SQLAlchemy Base, engine, session, migrations
│   │   ├── models/           # SQLite ORM models (projects, clients, meetings, live, requirements, evidence, briefs, etc.)
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   └── services/         # AI extraction, Faster-Whisper, Google Meet/Calendar, review & PDF export
│   ├── tests/                # Pytest integration & evaluation suite
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/              # Backend API client
│   │   ├── components/       # Layout, UI, and project/review panels
│   │   └── pages/            # Home, Overview, Clients, Projects, Tasks, Meetings, Google Meet, Extension Guide, Privacy, Settings
│   ├── .env.example
│   └── package.json
├── chrome-extension/         # Manifest V3 Google Meet recorder
├── docs/
│   ├── ONLINE_DEPLOYMENT.md  # Render Docker deployment & persistent disk guide
│   └── WEB_STORE_READINESS.md
├── scripts/                  # seed_sample_data.py, setup_whisper.py, build_extension_zip.py
├── Dockerfile                # Multi-stage Node + Python production build
├── .dockerignore
├── setup.bat / setup.ps1     # Automated Windows setup
└── start-dev.bat / .ps1      # Launch backend & frontend together
```

---

## Local Setup (Windows)

### Option A: Automated One-Command Setup (Recommended)

```powershell
git clone https://github.com/kratikachauhan1/Brief-Ready.git
cd Brief-Ready
.\setup.bat
```

`setup.bat` (running `setup.ps1`) automatically:
1. Creates `backend\.venv` and installs all backend dependencies (`faster-whisper`, `ctranslate2`, `fpdf2`, FastAPI, SQLAlchemy).
2. Copies `backend\.env.example` → `backend\.env` and `frontend\.env.example` → `frontend\.env` *(only if missing — never overwrites existing `.env` files)*.
3. Installs frontend `node_modules`.
4. Initializes SQLite and safely seeds starter agency records **only if the database is empty** (`--if-empty`).
5. Checks available disk space, **downloads and verifies the pinned Faster-Whisper model (`small`)** into `backend\models\whisper` *(internet required once; gitignored)*.

Start both servers together:
```powershell
.\start-dev.bat
```

### Option B: Manual Step-by-Step Setup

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

# 3. Initialize DB (seeds starter clients/projects ONLY if empty)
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

## Faster-Whisper Model Policy

- **Default model:** `small` (~465 MB download, balanced accuracy and speed on laptop CPUs).
- **Default device:** `WHISPER_DEVICE=auto` (uses `cuda` + `float16` if an NVIDIA GPU is detected, otherwise `cpu` + `int8`).
- **Persistent local cache:** `backend/models/whisper/` (override with `WHISPER_MODEL_DIR`).
- **Never committed to Git:** `backend/models/`, `models/`, `*.bin`, `*.onnx`, and `backend/recordings/` are gitignored.
- **Automatic bootstrap:** If you skip model download during setup (`.\setup.bat -SkipModelDownload`), the backend checks disk space and downloads the model automatically on first transcription or via **Settings**.
- **No ffmpeg needed for extension `.wav` recordings:** Stereo 16 kHz PCM16 `.wav` files are split into Channel 0 (Client) and Channel 1 (You) using Python's stdlib `wave` module.

---

## Chrome Extension Setup

1. Open `http://127.0.0.1:5173/help/extension` and click **Download ZIP** (or load `chrome-extension/` directly).
2. Extract the ZIP so `manifest.json` sits directly inside the extracted folder.
3. Open `chrome://extensions`, enable **Developer mode**, click **Load unpacked**, and select that folder.
4. Pin **BriefReady** to your Chrome toolbar.
5. In BriefReady, open **Meetings → Pair Extension**, generate a 6-character code, and connect inside the popup.
6. Click **Mic Setup** once to grant microphone permission and select your physical microphone.

To rebuild the release ZIP and SHA-256 checksum:
```powershell
.\backend\.venv\Scripts\python.exe scripts\build_extension_zip.py
```

---

## Environment Variables

Never commit `.env`, `*.db`, `*.bak`, `backend/recordings/`, or `backend/models/`.

| Variable | Default / Required | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./briefready.db` | SQLite database path |
| `FRONTEND_URL` | `http://127.0.0.1:5173` | Frontend URL for OAuth redirects and links |
| `SEED_SAMPLE_DATA_ON_EMPTY` | `true` | Seeds starter clients/projects only when DB is empty |
| `WHISPER_MODEL` | `small` | `tiny`, `base`, `small`, `medium`, or `large-v3` |
| `WHISPER_DEVICE` | `auto` | `auto`, `cpu`, or `cuda` |
| `WHISPER_COMPUTE_TYPE` | `int8` | `int8` (CPU) or `float16` (GPU) |
| `GEMINI_API_KEY` | Optional | Enables Gemini requirement & suggestion extraction (server-side only; never exposed to browser) |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model ID |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Optional | Enables Google Calendar & Meet OAuth 2.0 integration |
| `GOOGLE_REDIRECT_URI` | Auto on Render (`RENDER_EXTERNAL_URL`), else `http://127.0.0.1:8000/api/integrations/google-meet/callback` | OAuth callback URL matching Google Cloud Console |
| `LOCAL_WHISPER_ENABLED` | `true` locally / `false` on Render (`APP_ENV=production`) | Disables local Faster-Whisper downloads on cloud deployments |

---

## Online Deployment (Render / Docker)

BriefReady includes a multi-stage `Dockerfile` that builds the React frontend and serves it alongside the FastAPI backend on a single port (`${PORT:-8000}`).

- Full step-by-step Render setup, persistent disk configuration (`/var/data`), and environment variable recommendations are documented in **[docs/ONLINE_DEPLOYMENT.md](docs/ONLINE_DEPLOYMENT.md)**.
- Chrome Web Store readiness notes are in **[docs/WEB_STORE_READINESS.md](docs/WEB_STORE_READINESS.md)**.

---

## Testing & Verification

```powershell
# Backend test suite (isolated temp SQLite database; excludes stale Deepgram test file)
cd backend
.\.venv\Scripts\python.exe -m pytest -v --ignore=tests/test_phase_c_live.py

# Frontend production build
cd frontend
npm.cmd run build

# Rebuild & verify extension ZIP
.\backend\.venv\Scripts\python.exe scripts\build_extension_zip.py
```

---

## Troubleshooting

- **Backend won't start / venv missing (local Windows):** Run `.\setup.bat` from the repo root. *(Not needed on Render — Docker builds automatically.)*
- **Model download failed (local only):** Check internet access & free disk space (`>=1.5 GB`), then retry in **Settings → Local Faster-Whisper Model** or run `scripts\setup_whisper.py`. *(On Render, local Faster-Whisper is intentionally disabled via `LOCAL_WHISPER_ENABLED=false` to avoid memory/disk crashes — use Manual Transcript Import or Google Meet Import instead.)*
- **Upload failed after stopping a Meet recording:** Chunks stay buffered in Chrome IndexedDB — the extension targets your local backend (`http://127.0.0.1:8000`) by default. Start the local backend and click **Retry Upload** in the extension popup.
- **Gemini analysis skipped:**
  - *Local:* Add `GEMINI_API_KEY` (and optionally `GEMINI_MODEL=gemini-3.5-flash-lite`) to `backend/.env` and restart the backend.
  - *Render:* Add `GEMINI_API_KEY` and `GEMINI_MODEL` under **Render → Service → Environment** (never commit keys to Git). The key is sent strictly server-side via the `x-goog-api-key` header. Saved transcripts remain intact and can be re-analyzed anytime.
- **Google Meet / Calendar OAuth not configured:**
  - *Local:* Add `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` (`http://127.0.0.1:8000/api/integrations/google-meet/callback`) to `backend/.env`.
  - *Render:* Add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in **Render → Environment** (Render automatically supplies `RENDER_EXTERNAL_URL` for `FRONTEND_URL` and `GOOGLE_REDIRECT_URI`, or set them explicitly to your `https://<service>.onrender.com` URL).
  - In **Google Cloud Console**, enable **Google Calendar API** and **Google Meet REST API**, add the exact callback URL to **Authorized redirect URIs**, and add your Google account under **Test users** if the consent screen is in Testing mode.
