# BriefReady

**BriefReady** is a client & project intelligence workspace for freelancers and small agencies. It combines **client & project management**, **post-meeting Groq Whisper API transcription (`whisper-large-v3`)**, a consent-first **Chrome Manifest V3 Google Meet recorder**, optional **Google Gemini evidence-backed requirement extraction**, **human-in-the-loop brief review & PDF export**, and **Render Docker deployment**.

---

## Key Features

- **Workspace & Project Management:** Manage clients, projects, tasks, deadlines, and meeting history with automatic starter data seeding on empty databases (`SEED_SAMPLE_DATA_ON_EMPTY`).
- **Multiple Transcript Sources:**
  - **Chrome Extension + Groq Whisper API:** Record Google Meet calls via the Manifest V3 extension (`chrome-extension/`), split stereo `.wav` channels (Client vs. You), and transcribe post-meeting securely through the backend using Groq's `whisper-large-v3` API (with automatic chunking for recordings > 25 MB).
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
| **Transcription** | Groq Whisper API (`whisper-large-v3`) | Backend-only integration with PyAV chunking for >25 MB files |
| **Chrome Extension** | Manifest V3 (`chrome-extension/`) | Downloadable ZIP at `http://127.0.0.1:5173/help/extension` |
| **AI Analysis (External)** | Google Gemini REST API | Optional — requires internet & `GEMINI_API_KEY` |
| **Deployment** | Multi-stage `Dockerfile` + FastAPI static serving | See [docs/ONLINE_DEPLOYMENT.md](docs/ONLINE_DEPLOYMENT.md) |

> **Privacy & Honesty Note:** Audio transcription runs strictly through your backend via the **Groq Whisper API** (`GROQ_API_KEY`) — no Deepgram, no local Whisper models, and no API keys in the frontend or Chrome extension. **Gemini transcript analysis** sends text transcripts (never raw audio) to Google when `GEMINI_API_KEY` is configured. If either API is unavailable or unconfigured, recordings and transcripts remain safely preserved for retry.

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
│   │   └── services/         # AI extraction, Groq transcription, meeting audio, Google Meet/Calendar, review & PDF export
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
├── scripts/                  # seed_sample_data.py, build_extension_zip.py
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
1. Creates `backend\.venv` and installs all backend dependencies (FastAPI, SQLAlchemy, PyAV, NumPy, `fpdf2`).
2. Copies `backend\.env.example` → `backend\.env` and `frontend\.env.example` → `frontend\.env` *(only if missing — never overwrites existing `.env` files)*.
3. Installs frontend `node_modules`.
4. Initializes SQLite and safely seeds starter agency records **only if the database is empty** (`--if-empty`).

Add your `GROQ_API_KEY` to `backend\.env` to enable audio transcription.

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

# 4. Run backend (Terminal 1)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 5. Run frontend (Terminal 2)
cd frontend
npm.cmd run dev
```

---

## Audio Transcription (Groq Whisper API)

- **Single provider:** Groq Whisper API (`whisper-large-v3`), called strictly from the FastAPI backend (`backend/app/services/groq_transcription.py`).
- **No local models or Deepgram:** No model weights are downloaded or cached on disk, and no `faster-whisper`/`ctranslate2`/Deepgram packages are installed.
- **Large recordings (> 25 MB):** Automatically streamed, resampled to 16 kHz mono, and split into overlapping MP3 chunks via **PyAV** (`av`, embedded FFmpeg libraries) with boundary deduplication and temporary file cleanup.
- **Multilingual support:** Auto-detects English, Hindi, Hinglish, and other languages supported by `whisper-large-v3` (leave `GROQ_LANGUAGE=` blank).
- **Stereo Meet separation:** Extension `.wav` recordings are split into Channel 0 (Client) and Channel 1 (You) using Python's stdlib `wave` module.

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

Never commit `.env`, `*.db`, `*.bak`, or `backend/recordings/`.

| Variable | Default / Required | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./briefready.db` | SQLite database path |
| `FRONTEND_URL` | `http://127.0.0.1:5173` | Frontend URL for OAuth redirects and links |
| `SEED_SAMPLE_DATA_ON_EMPTY` | `true` | Seeds starter clients/projects only when DB is empty |
| `GROQ_API_KEY` | Required for transcription | Groq API key (server-side only; never exposed to browser or extension) |
| `GROQ_WHISPER_MODEL` | `whisper-large-v3` | Groq Whisper model ID |
| `GROQ_LANGUAGE` | Blank (auto-detect) | Optional ISO language code; leave blank for English/Hindi/Hinglish |
| `GROQ_MAX_FILE_MB` | `20` | Safe upload limit per chunk (below Groq's 25 MB limit) |
| `GROQ_CHUNK_SECONDS` | `600` | Target chunk duration for large recordings |
| `GROQ_CHUNK_OVERLAP_SECONDS` | `2.0` | Overlap window to avoid losing words at chunk boundaries |
| `GEMINI_API_KEY` | Optional | Enables Gemini requirement & suggestion extraction (server-side only; never exposed to browser) |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model ID |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Optional | Enables Google Calendar & Meet OAuth 2.0 integration |
| `GOOGLE_REDIRECT_URI` | Auto on Render (`RENDER_EXTERNAL_URL`), else `http://127.0.0.1:8000/api/integrations/google-meet/callback` | OAuth callback URL matching Google Cloud Console |

---

## Online Deployment (Render / Docker)

BriefReady includes a multi-stage `Dockerfile` that builds the React frontend and serves it alongside the FastAPI backend on a single port (`${PORT:-8000}`).

- Full step-by-step Render setup, persistent disk configuration (`/var/data`), and environment variable recommendations are documented in **[docs/ONLINE_DEPLOYMENT.md](docs/ONLINE_DEPLOYMENT.md)**.
- Chrome Web Store readiness notes are in **[docs/WEB_STORE_READINESS.md](docs/WEB_STORE_READINESS.md)**.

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

## Setup Notes

- **Automatic local bootstrap:** `.\start-dev.bat` automatically runs `setup.ps1` if the virtual environment is missing and creates `.env` files from examples on first run.
- **Resilient uploads:** Recordings recorded with the Chrome extension are buffered safely in IndexedDB with idempotent retry support until confirmed by the backend.
- **Gemini & Google OAuth:** Configure keys in `backend/.env` for local runs or in **Render → Environment** for hosted deployments (never committed to Git).
- **Cloud deployment:** On Render, audio transcription uses the Groq Whisper API (`GROQ_API_KEY`) directly from the backend — zero local model downloads — alongside project management, requirement review, PDF export, transcript import, Google Calendar/Meet OAuth, and Gemini AI analysis.
