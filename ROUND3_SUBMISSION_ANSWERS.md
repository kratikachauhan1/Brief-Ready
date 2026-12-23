# BriefReady — Round 3 Submission Answers

**Team:** Code Swift  
**Track:** AI/ML  
**Members:** Divyansh Kumar (Backend) · Kratika Chauhan (Frontend, Leader) · Arya Chaudhary (Research) · Fauzia Khan (UI/UX)  
**College:** Galgotias College of Engineering and Technology (CSE, B.Tech 2nd Year)

---

## PART 1 — Submission Questions

### 1. What You Built

Below are the features that are fully implemented and working in the current repository:

- Local workspace setup with an automatic default user and editable workspace profile.
- Public home landing page with workflow overview and downloadable Chrome extension package with SHA-256 metadata.
- Live workspace overview dashboard showing active projects, clients, overdue tasks, upcoming deadlines, scheduled meetings, pending AI suggestions, and recent activity.
- Client management with full CRUD, search, linked projects, feedback, requirements, links, and activity view.
- Project management with full CRUD, filtering by type/status/priority/client, budget and date tracking, and flat one-click navigation to all project tools.
- Task management across workspace and project views with status, priority, due dates, overdue flags, milestone links, and source traceability.
- Ordered project milestones with due dates, statuses, and linked task completion counts.
- Client feedback tracking linked to deliverables with action-required flags, response notes, and approval status.
- Decisions and commitments register tracking responsible party (`freelancer`, `client`, `shared`), due dates, statuses, and linked sources/requirements.
- External document and resource links attached to clients or projects.
- Append-only project activity timeline logging actions across workspace, clients, projects, requirements, briefs, meetings, transcripts, and tasks.
- Requirement review and conflict resolution workflow supporting `STATED`, `UNCLEAR`, `MISSING`, and `CONFLICT` statuses, polarity, actor type, edits, approvals, rejections, and audit history.
- Customizable project-type checklists for 9 project types with live coverage status (`COVERED`, `UNCLEAR`, `CONFLICT`, `MISSING`, `DISABLED`).
- Automatic rule-based client question generator driven by missing/unclear requirements and uncovered required checklist items, plus full manual CRUD.
- Editable project brief builder combining approved scope, unresolved items, exclusions, commitments, open questions, and evidence quotes.
- Binary PDF project brief export generated server-side with `fpdf2`.
- Meeting scheduling linked to clients and projects with optional automatic Google Calendar event and Google Meet link creation plus link refresh polling.
- Google OAuth 2.0 integration with CSRF state validation, offline refresh tokens, scope checks, account disconnect, and Calendar/Meet event listing.
- Google Meet REST API v2 import for completed conference transcripts (when Workspace transcription is available) with deduplication and optional Gemini analysis.
- Chrome Extension (Manifest V3, v1.0.0) pairing via one-time 6-character codes exchanged for SHA-256 hashed `br_ext_*` Bearer tokens, with device listing and revocation.
- Consent-first dual-channel Google Meet audio recorder in the Chrome extension capturing Meet tab audio (`Ch 0` = Client) and microphone (`Ch 1` = You) separately as 16 kHz stereo PCM16 WAV, with speaker pass-through, real RMS level meters, persistent red `REC` badge, IndexedDB crash-safe buffering, duplicate-safe upload, and 11 clear UI states.
- Manual transcript import supporting `.txt`, `.docx`, `.vtt` file uploads (up to 5 MB) and pasted raw text with SHA-256 deduplication and speaker/timestamp preservation.
- Optional Google Gemini requirement extraction with Pydantic JSON validation, verbatim quote verification against source text, and non-destructive upsert that protects human-approved requirements.
- Optional Google Gemini transcript suggestion extraction across 7 item types (`requirement`, `action_item`, `deliverable`, `deadline`, `decision`, `commitment`, `unresolved_question`) with a pending approval queue where items only enter project records after explicit human approval.
- Automatic local Faster-Whisper model bootstrap with disk-space check, hardware detection (CPU `int8` / CUDA `float16`), download progress, and retry controls.
- In-app Chrome extension setup guide (`/help/extension`) and privacy policy page (`/privacy`).
- Safe automatic starter data seeding on an empty database (never overwrites existing user data).

*(Note: Post-meeting Faster-Whisper transcription works fully for recorded 16 kHz WAV audio; non-WAV audio formats are currently blocked by a PyAV compatibility issue and are listed in Question 4 instead of above.)*

---

### 2. Technology and Implementation Details

- **Frontend:** React 18, Vite 6, Tailwind CSS 3, React Router 7, Lucide React icons, and native Fetch API wrapped in a single client (`frontend/src/api/client.js`). Vite proxies `/api` requests directly to FastAPI on port `8000` during local development.
- **Backend:** Python 3.14, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, `httpx`, `python-dotenv`, `python-multipart`, and `fpdf2` (pure-Python PDF export). It exposes 95 REST endpoints across 10 route modules under `/api`.
- **Database and Storage:** Local SQLite database (`backend/briefready.db`) with 25 tables (24 ORM models plus `alembic_version`) and foreign keys enabled via `PRAGMA foreign_keys=ON`. Audio recordings, transcription job state (`job.json`), and Faster-Whisper model weights are stored locally on disk (gitignored). The Chrome extension uses IndexedDB to buffer audio chunks safely before upload.
- **AI Models and APIs:**
  - **Speech-to-Text (local):** Faster-Whisper `1.2.1` + CTranslate2 `4.9.4` using the cached `small` model (~464 MB) on CPU `int8` (or CUDA `float16` if available). Runs offline after one-time download.
  - **Language Model (optional external API):** Google Gemini REST API (`generateContent`) in structured JSON mode (`temperature: 0.1`). Sends text transcripts only when `GEMINI_API_KEY` is configured; skips cleanly if absent.
  - **Google APIs (optional):** Google OAuth 2.0, Google Calendar API v3 (event scheduling and Meet links), and Google Meet REST API v2 (completed conference transcripts).
- **How Components Work Together:**
  1. The React web app manages clients, projects, tasks, requirements, checklists, and briefs through FastAPI REST endpoints backed by SQLite.
  2. Users either paste/upload transcripts (`.txt`, `.docx`, `.vtt`), import a completed Google Meet transcript, or record a live Meet call using the paired Chrome extension.
  3. After the meeting stops, the extension uploads the stereo WAV file with an idempotency key to FastAPI, which launches a background Faster-Whisper thread to transcribe both speakers locally and save timestamped chunks plus a `Source` record.
  4. If `GEMINI_API_KEY` is set, Gemini extracts structured requirements or 7 types of pending suggestions. Every quote is checked verbatim against the saved text, and a human approves or dismisses each item before it updates official project records.
- **Technically Challenging Parts We Implemented:**
  - **Bot-free dual-channel Meet recording in Manifest V3:** Using a Chrome offscreen document and `AudioWorklet`, we record remote Meet tab audio (`Ch 0`) and microphone audio (`Ch 1`) separately at 16 kHz PCM16 while passing tab audio back to speakers so the user can still hear the call. Chunks buffer in IndexedDB and are deleted only after upload succeeds.
  - **Zero-`ffmpeg` stereo splitting and PyAV bypass:** On Windows laptops without `ffmpeg`, we split stereo WAV channels using Python's built-in `wave` + `struct` modules, skip silent channels via RMS energy checks to avoid Whisper hallucinations, and load mono WAV straight into `float32` NumPy arrays to bypass a broken PyAV dependency.
  - **Verbatim evidence verification and non-destructive AI updates:** Every AI-extracted quote is verified against the raw transcript (exact, case-insensitive, or whitespace-normalized match) with character offsets. Re-running AI analysis never overwrites human-approved requirements; it logs proposed changes to `requirement_history` instead.
  - **Secure local extension pairing:** One-time 6-character codes (10-minute expiry) exchange for `br_ext_*` Bearer tokens stored only as SHA-256 hashes, with instant device revocation.

---

### 3. What Changed From Your Original Proposal, and Why?

Compared to our Round 1 presentation, we made the following changes based on real engineering constraints, privacy, and cost:

- **Finalized Backend & Database (Changed):** Round 1 left the backend undecided ("Flask or FastAPI") and planned no local database ("PostgreSQL later"). We built on **FastAPI + SQLite + SQLAlchemy + Alembic** for automatic Pydantic validation, zero-setup local storage, and easy future migration to PostgreSQL.
- **Replaced Live Cloud STT with Post-Meeting Local Faster-Whisper (Changed/Replaced):** Instead of live WebSocket streaming through a paid cloud service (Deepgram, which was briefly prototyped and removed) or a meeting bot, we shifted to **local post-meeting Faster-Whisper** because it costs \$0, keeps raw audio on the user's computer, and avoids visible bots joining client calls.
- **Added Chrome Extension Dual-Channel Recorder (Added):** Round 1 only proposed manual text paste and Google Meet REST API import. Because personal Gmail accounts cannot generate Google Meet API transcripts, we built a **Manifest V3 Chrome extension** that reliably captures both speakers on any Google Meet call.
- **Skipped Workspace Events + Pub/Sub (Removed/Deferred):** Instead of running cloud webhook listeners, users trigger Meet transcript imports directly or use the Chrome extension. This keeps the app fully local without cloud hosting.
- **Expanded into Full Client & Project Management (Added):** Beyond the Round 1 intake brief flow, we added clients, tasks, milestones, client feedback, decisions/commitments, resource links, activity timelines, and a live `/overview` dashboard so freelancers can manage the full project after approval.
- **Expanded Checklists & File Imports (Added):** Checklists grew from E-commerce only to **9 project types**. Manual input grew from pasted text to `.txt`, `.docx`, and `.vtt` file uploads plus a 7-type suggestion approval queue and **PDF brief export**.
- **Added Google Calendar Scheduling & Setup Pages (Added):** Added Calendar v3 Meet link scheduling, a public landing page (`/`), extension setup guide (`/help/extension`), privacy policy (`/privacy`), and automatic empty-DB seeding.
- **Removed Demo/Showcase Mode (Removed):** Any separate hackathon demo mode was intentionally removed so judges see the real working app.
- **Kept Local-First Instead of Cloud Deployment (Changed):** Round 1 mentioned hosting a persistent backend/worker. To stay \$0 and protect client data, BriefReady currently runs locally (`localhost:5173` / `:8000`) with no cloud deployment or multi-user login yet.

---

### 4. What Does NOT Work Yet?

Being completely honest about verified limitations, bugs, and gaps:

- **Non-WAV audio uploads fail:** `.mp3`, `.m4a`, `.webm`, `.ogg`, and `.flac` uploads hit a `TypeError` because `faster-whisper==1.2.1` passes `metadata_errors` to `av==19.1.0`, which removed that argument. Only 16 kHz WAV files bypass PyAV and transcribe reliably.
- **No web UI login or multi-user authentication:** The web app runs as a single local default user (`local@briefready.app`). It must not be exposed to the public internet without adding real auth and access control.
- **Google Meet API transcript restriction:** Meet v2 transcripts only exist when native transcription was turned on under an eligible paid Google Workspace plan. Personal Gmail accounts cannot fetch transcripts via the Meet API (use the Chrome extension instead).
- **Gemini extraction requires internet, API key, and sends full text in one prompt:** Without `GEMINI_API_KEY`, AI extraction is skipped (transcripts are still saved). Very long multi-hour transcripts are sent in one call with no chunking, which can hit token limits or 60-second timeouts. Also, the key is currently sent in the URL query parameter (`?key=...`) instead of the `x-goog-api-key` header.
- **Gemini default model config mismatch:** `backend/app/core/config.py` defaults `GEMINI_MODEL` to `gemini-3.5-flash-lite`, while `.env.example` and service fallbacks use `gemini-2.5-flash`.
- **In-memory background state:** Whisper jobs run in Python daemon threads (`_active_threads` + `job.json`) and OAuth CSRF states live in memory (`_PENDING_STATES`). Restarting the backend mid-job or mid-OAuth interrupts the active task (the WAV file stays on disk and can be retried).
- **Plaintext OAuth tokens in SQLite:** Google access and refresh tokens are stored unencrypted in local SQLite.
- **Database integrity gaps on older tables:** App startup calls `create_all()` instead of running Alembic migrations automatically, and 3 legacy tables (`projects`, `google_oauth_tokens`, `sources.client_id`) lack enforced SQLite foreign keys on the live migrated database.
- **Legacy Deepgram leftovers and minor inconsistencies:** Unused `stt_provider.py`, broken `test_phase_c_live.py` (references removed Deepgram settings), `transcript_chunks.provider` default still set to `'deepgram'`, `(Live Transcript)` naming strings, unused `ProjectHistoryPage.jsx`, and legacy purple PDF header color `(109, 40, 217)`.
- **Incomplete test coverage and no CI/CD:** 4 of 9 backend test files (`test_ai_and_meet.py`, `test_evaluation_suite.py`, `test_google_meet_calendar.py`, and stale `test_phase_c_live.py`) were not re-executed in the latest audit. There are zero frontend, Chrome extension, or end-to-end automated tests, and no Docker or CI/CD pipeline.
- **Chrome extension not on the Chrome Web Store:** It is packaged and audited, but not yet submitted or published. Users currently load it unpacked or from the local ZIP.
- **Missing planned product features:** No dedicated narrative meeting summary tab, no AI chatbot/Q&A over projects, no email/push notifications, and no automated Scope Creep Radar or Requirement Timeline yet.

---

## PART 2 — Our Three Improvements for Round 3

These three improvements work together as one product vision: BriefReady understands client communication from multiple sources and converts it into organised, actionable project intelligence. All three are **planned Round 3 commitments** and are not yet implemented.

**Improvement 1:** **Audio Recording Upload & Intelligence** — Let users upload audio recordings of client conversations directly into BriefReady. BriefReady will transcribe the uploaded audio, extract client requirements, decisions, deadlines, tasks and commitments, organise them into the relevant project, and preserve the original conversation evidence. *User benefit:* Users can simply upload a recording instead of manually typing or entering meeting information.

**Improvement 2:** **WhatsApp Chat Import & Intelligence** — Let users export their client conversations from WhatsApp and upload the exported chat file to BriefReady. Initially, BriefReady will support standard WhatsApp text exports (`.txt`) — without promising attachment or media analysis. It will read the chat, identify client requirements, decisions, deadlines, tasks and commitments with message timestamps and sender context, and organise them into the relevant project. *User benefit:* Informal client requests and approvals made over WhatsApp become structured, traceable project records.

**Improvement 3:** **Unified Client Communication Intelligence** — Combine information from existing meetings, uploaded audio recordings and imported WhatsApp conversations into one unified project communication timeline. BriefReady will detect conflicting client instructions, identify changes to approved requirements and project scope, track decisions, commitments, deadlines and pending tasks, show original conversation evidence for every extracted item, and let users review and approve proposed changes before updating project records. *User benefit:* Freelancers and agencies get one reliable place to understand everything discussed and agreed upon with their clients.
