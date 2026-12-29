# BriefReady

**Turn client calls, audio recordings, and WhatsApp chats into clear, agreed project plans.**

BriefReady is a smart, friendly workspace built for freelancers, consultants, and small agencies. Instead of typing notes by hand or scrolling through endless chats, just drop in your talk — BriefReady turns it into clean requirements, tasks, dates, questions, and a ready-to-share PDF brief.

**Live Website:** [https://briefready.com.cv/](https://briefready.com.cv/)  
Hosted on **Render** (Docker) with a **Neon.tech PostgreSQL** cloud database.

---

## Why People Use BriefReady

When clients talk casually on calls or WhatsApp, important details get missed, dates clash, and extra work sneaks in. BriefReady fixes that in three simple rules:

1. **Every point has proof** — linked to the client's exact words, who said it, and when.
2. **Clear labels anyone can read** — every idea is sorted into:
   - **STATED** — clearly said by the client
   - **UNCLEAR** — mentioned, needs a bit more detail
   - **MISSING** — important checklist item nobody talked about yet
   - **CONFLICT** — two messages say different things
3. **You are always the boss** — nothing changes your approved plan until you click **Approve**.

---

## What's Included (Finished Product)

### 1. Audio Recording Upload & Intelligence
- Upload call recordings straight into any project (**MP3, WAV, M4A, WebM, OGG, FLAC, AAC, MP4**).
- Powered by **Groq Whisper (`whisper-large-v3`)** — turns voice into clear, labeled text.
- **Handles big calls automatically:** files over 25 MB are split into safe pieces with zero lost words.
- **Multilingual:** automatically understands English, Hindi, Hinglish, and more.
- Pulls out requirements, decisions, deadlines, tasks, client promises, and your promises — with original audio playback and download saved right beside the notes.

### 2. WhatsApp Chat Import & Intelligence
- Export any client chat from **Android or iPhone** as a `.txt` file and upload it *(text only; no media files)*.
- **Preview before saving:** check sender names, dates, and message count first.
- Handles multi-line messages and different date styles, and never imports the same chat twice.
- Keeps every sender name and timestamp, and separates casual chat ideas from real agreed decisions.

### 3. One Smart Timeline & Scope Guard
- Brings **meetings, uploaded audio, WhatsApp chats, transcripts, and notes** into **one searchable project timeline**.
- Compares new talks against your approved plan to catch **deadline clashes, extra features, and removed work**.
- Shows the **old agreed line next to the new quote** so you never have to guess.
- Choose **Approve**, **Edit & Approve**, **Keep Old**, or **Reject** — every decision is saved in an audit log.

### 4. Redesigned Google Meet Chrome Extension (v1.0.0)
- **No bots joining your call!** Record Google Meet right from Chrome with a fresh, modern popup design.
- Pair safely with a **6-character code**, tick participant consent, and see a clear red **REC** badge.
- Records **Client (Meet tab)** and **You (microphone)** on two separate tracks so speakers never mix up — and you still hear the call normally.
- One-click switch between **Render (Live)** and **Localhost** right inside the popup settings.
- Download the ready ZIP right from the **Get Extension** page inside BriefReady.

### 5. Full Client & Project Workspace
- **One Smart Home Box:** type notes, drop an audio file, or upload a WhatsApp `.txt` chat from one calm box with helpful looping prompts.
- **Warm Light Beige & Dark Mode:** switch themes in one click (plus an optional gentle snowfall & snowman toggle on Home!).
- **Clients, Projects, Tasks & Milestones:** live Dashboard, overdue task alerts, client feedback, promises register, resource links, and activity timeline.
- **9 Ready Project Checklists:** Web App, Mobile App, SaaS Platform, AI/Data, E-commerce, API/Backend, Internal Tool, UI/UX Redesign, and Other.
- **Client Questions & PDF Brief Export:** automatically builds clear questions to ask your client and exports a clean, signed-off **PDF brief**.
- **Google Calendar & Meet Integration:** connect Google once to schedule calls, create Meet links automatically, and import finished Workspace transcripts.
- **Never Saves Twice:** smart duplicate checks protect your audio files, WhatsApp chats, and transcripts.

---

## How It Works (5 Simple Steps)

1. **Add a client talk** — paste notes, upload a `.txt`/`.docx`/`.vtt` file, upload call audio, import a WhatsApp `.txt` chat, or record Google Meet with the Chrome extension.
2. **Turn voice into text** — Groq Whisper transcribes audio with timestamps and speaker labels.
3. **Read with AI** — Google Gemini finds requirements, tasks, dates, decisions, promises, and open questions — and checks every quote against the real words.
4. **Spot changes & clashes** — the Smart Timeline compares new talks against your approved plan.
5. **You approve & export** — click Approve to update your tasks, checklist, questions, and clean PDF brief.

---

## Our Journey — How We Built It Better

Along the way, we tested real calls and real cloud servers to pick the simplest, fastest tools:

- **Voice to Text:** We first tried **Deepgram** (live streaming) → switched to **Faster-Whisper** (local laptop model) → and finally moved to **Groq Whisper API (`whisper-large-v3`)**. Now it runs smoothly on both Render cloud and laptops, handles huge files automatically, and understands English, Hindi, and Hinglish.
- **Database:** Started with local SQLite only → added **Neon.tech Cloud PostgreSQL** for reliable live hosting while keeping SQLite available for quick local runs.
- **Inputs:** Grew from pasted text notes → full support for **8 audio formats, WhatsApp `.txt` chats, transcript files, and our Google Meet Chrome extension**.
- **Design:** Upgraded from starter screens → a calm **warm beige & dark charcoal product UI** with one smart Home drop box and a freshly redesigned extension popup.

---

## Tech Stack

| Part | Tools Used |
| --- | --- |
| **Web App (Frontend)** | React 18, Vite 6, Tailwind CSS 3, React Router 7, Lucide Icons (15 pages) |
| **Server (Backend)** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2 (**115 API endpoints**) |
| **Database** | **Neon.tech PostgreSQL** (`psycopg`) & SQLite, SQLAlchemy 2.0, Alembic (**29 tables**) |
| **Voice to Text** | **Groq Whisper API** (`whisper-large-v3`) + **PyAV** chunking for large files |
| **AI Reading** | **Google Gemini API** (`gemini-3.5-flash-lite`) — server-side only |
| **Chrome Extension** | Manifest V3, two-track audio capture, IndexedDB backup, Render & Local presets |
| **Google Integration** | Google OAuth 2.0, Google Calendar API v3, Google Meet REST API v2 |
| **PDF & Hosting** | `fpdf2` PDF export, multi-stage **Dockerfile**, live on **Render** (`briefready.com.cv`) |

---

## Privacy & Safety First

- **Your API keys stay hidden:** `GROQ_API_KEY`, `GEMINI_API_KEY`, and Google OAuth secrets live only on the server — never inside the browser or Chrome extension.
- **Consent before recording:** the Chrome extension requires explicit consent confirmation and shows a red **REC** badge whenever recording is active.
- **Human in the loop:** AI suggestions never change approved requirements or deadlines without your click.
- **Safe re-analysis:** running AI again protects approved scope and records every change in history.

---

## Project Structure

```text
Brief-Ready/
├── backend/                  # FastAPI backend (115 endpoints, 29 DB tables, 68 tests)
│   ├── app/
│   │   ├── api/routes/       # Audio, WhatsApp, timeline, intelligence, projects, clients, meetings, Google Meet, review
│   │   ├── core/             # Environment config
│   │   ├── db/               # SQLAlchemy setup (Neon PostgreSQL / SQLite)
│   │   ├── models/           # Database models
│   │   ├── schemas/          # Request & response validation
│   │   └── services/         # Groq Whisper, WhatsApp parser, timeline, scope guard, Gemini AI, PDF export
│   ├── alembic/              # Database migrations
│   └── tests/                # 68 automated pytest checks
├── frontend/                 # React + Vite + Tailwind web app (warm beige & dark themes)
│   └── src/
│       ├── api/              # Clean API client
│       ├── components/       # Audio, WhatsApp, Timeline, Scope Conflicts, Tasks, Brief, Layout & Winter theme
│       └── pages/            # Home, Dashboard, Meet, Projects, Tasks, Clients, Extension Guide, Settings & more
├── chrome-extension/         # Redesigned Manifest V3 Google Meet recorder (v1.0.0)
├── scripts/                  # Sample data seeding & extension ZIP builder
├── Dockerfile                # Builds frontend + backend into one app for Render
├── setup.bat / setup.ps1     # One-command Windows setup
└── start-dev.bat / .ps1      # Starts backend and frontend together
```

---

## Run BriefReady on Your Computer

### Quick Start (Windows)

```powershell
git clone https://github.com/kratikachauhan1/Brief-Ready.git
cd Brief-Ready
.\setup.bat
```

1. Open `backend/.env` and add your keys (`GROQ_API_KEY`, plus optional `GEMINI_API_KEY` and Google OAuth keys).
2. Run both the server and web app together:

```powershell
.\start-dev.bat
```

3. Open **`http://127.0.0.1:5173`** in your browser. *(API docs live at `http://127.0.0.1:8000/docs`.)*

On first launch, BriefReady automatically sets up the database and adds friendly starter data if the workspace is empty.

---

## Key Environment Variables

Copy `backend/.env.example` to `backend/.env` (never commit `.env` files to Git):

| Variable | Needed? | What It Does |
| --- | --- | --- |
| `DATABASE_URL` | Yes | PostgreSQL URL (e.g. Neon.tech) or SQLite path (`sqlite:///./briefready.db`) |
| `GROQ_API_KEY` | For audio | Enables Groq Whisper voice-to-text (server-side only) |
| `GROQ_WHISPER_MODEL` | Optional | Defaults to `whisper-large-v3` |
| `GROQ_LANGUAGE` | Optional | Leave blank to auto-detect English, Hindi, Hinglish, and more |
| `GEMINI_API_KEY` | Optional | Enables AI extraction of requirements, tasks, and scope changes |
| `GEMINI_MODEL` | Optional | Defaults to `gemini-3.5-flash-lite` |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Optional | Enables Google Calendar & Meet connection |
| `GOOGLE_REDIRECT_URI` | Optional | Auto-configured on Render via `RENDER_EXTERNAL_URL` |
| `SEED_SAMPLE_DATA_ON_EMPTY` | Optional | Adds starter sample data on an empty database (`true` by default) |

---

## Hosting (Render + Docker)

BriefReady ships with a single multi-stage `Dockerfile` that builds the React app and serves both the website and API from one URL:

1. Connect this repository in **Render → New → Web Service** and choose **Docker**.
2. Add your environment variables (`DATABASE_URL` pointing to **Neon.tech PostgreSQL**, `GROQ_API_KEY`, `GEMINI_API_KEY`, and optional Google OAuth keys).
3. Attach your custom domain and deploy!

---

## Testing & Verification

```powershell
# Run all 68 backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Build the production frontend
cd frontend
npm.cmd run build

# Rebuild the Chrome extension download ZIP
.\backend\.venv\Scripts\python.exe scripts\build_extension_zip.py
```

---

## Team Code Swift

**Track:** AI/ML · **College:** Galgotias College of Engineering and Technology (CSE, B.Tech 2nd Year)

- **Kratika Chauhan** — Team Leader & Frontend
- **Divyansh Kumar** — Backend
- **Arya Chaudhary** — Research
- **Fauzia Khan** — UI/UX
