# BriefReady — Complete Technical & Product Documentation

> **Document Type:** Repository-Verified Technical & Product Knowledge Base  
> **Repository Root:** `d:\Brief-ready`  
> **Application Version:** Backend API `0.2.0` · Frontend `0.1.0` · Chrome Extension `1.0.0` (Manifest V3)  
> **Architecture Model:** Local-First Full-Stack Web App + Chrome Extension + Local Faster-Whisper STT + Optional External Google Gemini & Google Workspace APIs  
> **Last Audited:** 2026-12-21  
> **Verification Notice:** Every claim, endpoint, schema column, file path, and implementation status in this document was verified directly against the repository source code and local SQLite schema inspection. No application source code was modified during this audit, and no secrets, tokens, API keys, or personal email addresses are included.

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Complete Feature Inventory](#2-complete-feature-inventory)
- [3. Complete Technology Stack](#3-complete-technology-stack)
- [4. Complete System Architecture](#4-complete-system-architecture)
- [5. End-to-End User Workflow](#5-end-to-end-user-workflow)
- [6. Meeting Audio and Transcription Pipeline](#6-meeting-audio-and-transcription-pipeline)
- [7. AI Implementation and Intelligence](#7-ai-implementation-and-intelligence)
- [8. Backend API Documentation](#8-backend-api-documentation)
- [9. Database Design and Data Models](#9-database-design-and-data-models)
- [10. Google Integration and OAuth](#10-google-integration-and-oauth)
- [11. Security and Data Privacy](#11-security-and-data-privacy)
- [12. Project Directory Structure](#12-project-directory-structure)
- [13. Deployment and Execution Guide](#13-deployment-and-execution-guide)
- [14. Testing and Quality Assurance](#14-testing-and-quality-assurance)
- [15. Technical Decision Record](#15-technical-decision-record)
- [16. Current Limitations and Future Roadmap](#16-current-limitations-and-future-roadmap)
- [17. Final Project Summary](#17-final-project-summary)
- [Appendix A: Glossary of Technical Terms](#appendix-a-glossary-of-technical-terms)
- [Appendix B: Final Implementation Status Summary & Repo Inconsistencies](#appendix-b-final-implementation-status-summary--repo-inconsistencies)

---

## 1. Project Overview

### 1.1 What Is BriefReady?

**BriefReady** is a **local-first, AI-assisted client and project management platform** built for freelancers, independent consultants, and small agencies. It centralizes clients, projects, meetings, tasks, milestones, feedback, decisions/commitments, links, requirements, checklists, client questions, and exportable project briefs in a single workspace backed by a local SQLite database.

Alongside traditional project management, BriefReady captures dual-channel audio from Google Meet calls via a Manifest V3 Chrome extension, runs **post-meeting local speech-to-text transcription** using **Faster-Whisper** (`CTranslate2`), and optionally uses **Google Gemini** to extract structured, verbatim-quote-backed requirements and action-item suggestions that **only enter project records after explicit human approval**.

### 1.2 Problem It Solves

Freelancers and small agencies routinely lose scope clarity, verbal commitments, deadlines, and client feedback across fragmented meeting calls, chat logs, emails, and notes. Traditional project management tools track tasks after someone manually transcribes them, while cloud meeting bots add recurring cost, join calls visibly as third-party participants, and send raw audio to external servers.

BriefReady addresses this gap by combining:
- **Structured client-to-project management** (clients, projects, milestones, tasks, feedback, decisions/commitments, documents/links, activity timeline).
- **Evidence-backed requirement review** (atomic requirements classified as `STATED`, `UNCLEAR`, `MISSING`, or `CONFLICT`, with polarity, actor type, verbatim quote verification, checklists, open client questions, and PDF project brief export).
- **Bot-free, post-meeting local audio transcription** (Chrome extension records Meet tab audio and microphone on separate stereo channels; Faster-Whisper processes the audio locally after the meeting ends).
- **Human-in-the-loop AI governance** (extracted suggestions remain `pending` until explicitly approved or dismissed; approved requirements are never silently overwritten by AI re-analysis).

### 1.3 Target Users & Real-World Use Cases

| Target User | Primary Use Cases in BriefReady |
| --- | --- |
| **Independent Freelancers** | Capture discovery calls, turn verbal scope into verified requirements, spot missing checklist items before quoting, track tasks and client feedback. |
| **Technical Consultants** | Maintain decision logs, explicit exclusions/negations, conflict resolution history, and PDF briefs ready for client sign-off. |
| **Small Agencies (single-machine / local setup)** | Manage multiple clients and concurrent engagements with linked meetings, milestones, deliverable feedback, and shared local starter onboarding. |

### 1.4 Product Positioning & Differentiators

1. **Local-first storage and transcription:** SQLite database, audio recordings, and Faster-Whisper model inference all run on the developer's/user's own computer. No paid cloud hosting, no Deepgram, no Oracle Cloud, and no meeting bots are required.
2. **Post-meeting dual-channel processing (no live streaming STT):** Recording saves a 16 kHz stereo PCM16 `.wav` file with Channel 0 = Meet tab (`Client`) and Channel 1 = Microphone (`You (Freelancer)`). Transcription runs asynchronously **after** the meeting ends.
3. **Evidence verification against raw text:** Every AI-extracted requirement and transcript suggestion stores an `exact_quotation` that the backend checks against `source.raw_content` (exact, case-insensitive, or whitespace-normalized match) and flags `is_verified`.
4. **Non-destructive human approval workflow:** Transcript suggestions never mutate tasks, requirements, commitments, or questions automatically. Re-running AI analysis on a project source preserves human-approved requirements and logs proposed changes to `requirement_history`.
5. **Honest hybrid architecture disclosure:** While audio capture, storage, and transcription are local, **Google Gemini transcript analysis** and **Google Calendar/Meet OAuth** are optional external APIs that require internet connectivity and developer-configured credentials.

### 1.5 Objectives & Implementation Scope

| Objective | Current State |
| --- | --- |
| Centralized client & project management workspace | Implemented (`clients`, `projects`, `tasks`, `milestones`, `client_feedback`, `commitments`, `project_links`, `activity_events`) |
| Flat, one-click access to core freelancer tools (Requirement Review, Client Questions, Checklist, Brief & PDF) | Implemented in [`ProjectDetailPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ProjectDetailPage.jsx#L267-L307) |
| Post-meeting dual-channel recording via Chrome MV3 extension | Implemented in [`chrome-extension/`](file:///d:/Brief-ready/chrome-extension) (`v1.0.0`, unpublished on CWS) |
| Automatic local Faster-Whisper dependency pinning & model bootstrap | Implemented (`faster-whisper==1.2.1`, `ctranslate2==4.9.4`, `whisper_bootstrap.py`, `setup.bat`) |
| Optional Gemini-powered extraction with verbatim quote verification | Implemented (REST `generateContent`, Pydantic validation, non-destructive upsert) |
| Google Calendar Meet scheduling & Google Meet v2 transcript import | Implemented (OAuth 2.0, token refresh, async conference polling) |
| Multi-user web authentication / cloud SaaS deployment | Not implemented (single local default user, localhost-only design) |
| Separate Hackathon Judge/Demo/Showcase Mode | Intentionally removed prior to this audit (zero leftover demo routes/flags) |

---

## 2. Complete Feature Inventory

**Status Legend:**
- **Fully implemented:** Working end-to-end in code with UI, API, and DB persistence.
- **Partially implemented:** Core code works, but notable limitations or missing pieces remain.
- **Prototype:** Present only as minimal scaffolding or unintegrated code.
- **Planned/not implemented:** Not present in the repository.
- **Broken or currently inactive:** Present in the repo from earlier architecture, but inactive or non-functional against current config/routes.

### 2.1 Authentication, Workspace & User Management

| # | Attribute | Details |
|---|---|---|
| 1 | **Feature** | **Local Workspace & Default User** |
| 2 | What it does | Lazily creates and returns a single local default user (`local@briefready.app`, `password_hash=None`, `is_local_default=True`) and workspace (`slug="personal"`, `name="Personal Workspace"`). Allows editing workspace name and `workspace_type`. |
| 3 | Why it exists | Scopes all workspace-owned records (`clients`, `projects`, `meetings`, `tasks`, `milestones`, etc.) cleanly while supporting zero-friction local usage. |
| 4 | User interaction | View/edit workspace metadata in Settings (`/settings`). |
| 5 | Frontend | [`SettingsPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/SettingsPage.jsx), [`api/client.js`](file:///d:/Brief-ready/frontend/src/api/client.js#L41-L47) |
| 6 | Backend | [`workspace_service.py`](file:///d:/Brief-ready/backend/app/services/workspace_service.py), [`pm_service.py`](file:///d:/Brief-ready/backend/app/services/pm_service.py#L70-L102) |
| 7 | APIs | `GET /api/workspace`, `PATCH /api/workspace` |
| 8 | DB Models | `users`, `workspaces`, `workspace_members` |
| 9 | External Services | None |
| 10 | Dependencies | Required by every workspace-scoped service. |
| 11 | **Status** | **Fully implemented** (single-user local mode) |

| # | Attribute | Details |
|---|---|---|
| 1 | **Feature** | **Web UI User Registration / Login / Session Auth** |
| 2 | What it does | Multi-user sign-up, password login, JWT/cookie sessions, and RBAC enforcement for the web app. |
| 3 | Why it exists | Listed for audit completeness; `users.password_hash` column exists in the schema, and `workspace_members.role` exists. |
| 4 | User interaction | Not available; web UI opens directly into the local workspace. |
| 5 | Frontend | None |
| 6 | Backend | None (`password_hash` is always `None` on default local user). |
| 7 | APIs | None |
| 8 | DB Models | Schema placeholder columns only (`users.password_hash`, `workspace_members.role`) |
| 9 | External Services | None |
| 10 | Dependencies | N/A |
| 11 | **Status** | **Planned/not implemented** |

| # | Attribute | Details |
|---|---|---|
| 1 | **Feature** | **Chrome Extension Pairing & Bearer Token Auth** |
| 2 | What it does | Generates one-time, 6-character alphanumeric pairing codes (10-minute expiry) exchanged for `br_ext_...` Bearer tokens stored as SHA-256 hashes. Supports device listing and revocation. |
| 3 | Why it exists | Secures `/api/extension/*` endpoints so only explicitly paired Chrome extension instances can list workspace meetings, upload recordings, or poll transcription status. |
| 4 | User interaction | Generate code in **Meetings → Pair Extension** → paste into extension popup → manage/revoke devices in Meetings/Settings. |
| 5 | Frontend | [`MeetingsPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/MeetingsPage.jsx), [`chrome-extension/popup.js`](file:///d:/Brief-ready/chrome-extension/popup.js), [`chrome-extension/background.js`](file:///d:/Brief-ready/chrome-extension/background.js#L148-L208) |
| 6 | Backend | [`live_transcription.py`](file:///d:/Brief-ready/backend/app/services/live_transcription.py#L41-L124), [`live.py`](file:///d:/Brief-ready/backend/app/api/routes/live.py#L45-L188) |
| 7 | APIs | `POST /api/extension/pairing-code`, `POST /api/extension/pair`, `GET /api/extension/whoami`, `GET /api/extension/devices`, `DELETE /api/extension/devices/{device_id}` |
| 8 | DB Models | `extension_pairing_codes`, `extension_tokens` |
| 9 | External Services | None |
| 10 | Dependencies | Local workspace (`workspace_service`). |
| 11 | **Status** | **Fully implemented** |

### 2.2 Public Home Page, Dashboard & Analytics

| Feature | What It Does & How It Works | Frontend / Backend / API / DB | Status |
|---|---|---|---|
| **Public Home Page (`/`)** | Design-focused landing page with **Topbar only** (no workspace sidebar). Explains the 5-step BriefReady workflow, displays the downloadable Chrome extension ZIP with live SHA-256 metadata, and links to `/overview` and `/help/extension`. Uses `IntersectionObserver` scroll-reveal animations (`prefers-reduced-motion` aware). | [`HomePage.jsx`](file:///d:/Brief-ready/frontend/src/pages/HomePage.jsx) · Reads `/downloads/briefready-extension-meta.json` · No DB/API dependency | **Fully implemented** |
| **Workspace Overview (`/overview`)** | Operational dashboard computing live metrics directly from SQLite: active/total projects, total clients, pending/overdue tasks, upcoming milestone deadlines (21-day horizon), pending AI transcript suggestions, upcoming scheduled meetings, tasks requiring attention, and recent activity feed. | [`DashboardPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/DashboardPage.jsx) · [`dashboard.py`](file:///d:/Brief-ready/backend/app/api/routes/dashboard.py) · `GET /api/dashboard/stats`, `GET /api/dashboard/overview` · Models: `clients`, `projects`, `tasks`, `milestones`, `meetings`, `activity_events`, `transcript_suggestions`, `requirements`, `approvals`, `sources` | **Fully implemented** |
| **Advanced Analytics / Revenue Reporting** | Charts, utilization metrics, or time/billing analytics. | Not present in repo. | **Planned/not implemented** |

### 2.3 Client, Project, Task & Delivery Management

| Feature | What It Does & Key Details | Frontend | Backend / API / DB | Status |
|---|---|---|---|---|
| **Client Management** | Full CRUD for client profiles (name, company, email, phone, website, company/contact info, notes), search, client detail view aggregating linked projects, feedback, requirements, links, and activity, plus client-level links. | [`ClientsPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ClientsPage.jsx), [`ClientDetailPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ClientDetailPage.jsx) | [`clients.py`](file:///d:/Brief-ready/backend/app/api/routes/clients.py), [`pm_service.py`](file:///d:/Brief-ready/backend/app/services/pm_service.py#L104-L373) · 6 endpoints under `/api/clients` · `clients`, `project_links`, `activity_events` | **Fully implemented** |
| **Project Management** | Create/edit/delete projects linked to a client with type, status (`planning`, `not_started`, `in_progress`, `on_hold`, `waiting_for_client`, `in_review`, `completed`, `cancelled`, plus legacy `draft`, `source_added`, `approved`), priority, dates, budget/currency, and optional initial conversation source. Real aggregate counts computed per project. Flat vertical section rail exposes all tools in 1 click. | [`ProjectsPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ProjectsPage.jsx), [`CreateProjectPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/CreateProjectPage.jsx), [`ProjectDetailPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ProjectDetailPage.jsx) | [`projects.py`](file:///d:/Brief-ready/backend/app/api/routes/projects.py), [`project_service.py`](file:///d:/Brief-ready/backend/app/services/project_service.py) · 8 endpoints under `/api/projects` · `projects`, `sources`, `requirements`, `approvals`, `activity_events` | **Fully implemented** |
| **Task Management** | Workspace-wide and project-scoped task CRUD with status (`not_started`, `in_progress`, `waiting_for_client`, `in_review`, `completed`), priority (`low`, `medium`, `high`, `urgent`), due dates, overdue flags, milestone association, source traceability, and filters. | [`TasksPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/TasksPage.jsx), [`TasksBoardPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/pm/TasksBoardPanel.jsx) | [`pm.py`](file:///d:/Brief-ready/backend/app/api/routes/pm.py#L53-L244), [`pm_service.py`](file:///d:/Brief-ready/backend/app/services/pm_service.py#L531-L753) · 8 endpoints (`/api/tasks`, `/api/projects/{id}/tasks`) · `tasks` | **Fully implemented** |
| **Milestones** | Ordered delivery milestones per project with due dates, statuses (`not_started`, `in_progress`, `completed`, `delayed`), and linked task completion counts. | [`MilestonesPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/pm/MilestonesPanel.jsx) | [`pm.py`](file:///d:/Brief-ready/backend/app/api/routes/pm.py#L119-L176) · 4 endpoints · `milestones` | **Fully implemented** |
| **Client Feedback** | Track deliverable-linked client feedback (`new_feedback`, `under_review`, `changes_required`, `waiting_for_client`, `approved`, `resolved`), `action_required`, response notes, and approval status. | [`FeedbackPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/pm/FeedbackPanel.jsx) | [`pm.py`](file:///d:/Brief-ready/backend/app/api/routes/pm.py#L249-L309) · 4 endpoints · `client_feedback` | **Fully implemented** |
| **Decisions & Commitments** | Track explicit `decision` and `commitment` items with responsible party (`freelancer`, `client`, `shared`), due date, status (`open`, `completed`, `cancelled`), and optional source/requirement links. | [`CommitmentsPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/pm/CommitmentsPanel.jsx) | [`pm.py`](file:///d:/Brief-ready/backend/app/api/routes/pm.py#L314-L374) · 4 endpoints · `commitments` | **Fully implemented** |
| **Documents & Links** | Attach external URLs (`document`, `design`, `repo`, `reference`, `other`) to clients or projects. | [`LinksPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/pm/LinksPanel.jsx) | [`pm.py`](file:///d:/Brief-ready/backend/app/api/routes/pm.py#L379-L429), `clients.py` · 5 endpoints · `project_links` | **Fully implemented** |
| **Activity Timeline** | Append-only chronological audit trail logged across workspace, client, project, requirement, brief, meeting, transcript, task, milestone, feedback, commitment, and link mutations. | [`ActivityTimeline.jsx`](file:///d:/Brief-ready/frontend/src/components/pm/ActivityTimeline.jsx) | `workspace_service.log_activity()`, `GET /api/projects/{project_id}/activity` · `activity_events` | **Fully implemented** |

### 2.4 Requirements, Checklists, Questions & Brief Export

| Feature | What It Does | Frontend | Backend / API / DB | Status |
|---|---|---|---|---|
| **Requirement Review & Conflict Resolution** | Review AI-extracted atomic requirements (`STATED`, `UNCLEAR`, `MISSING`, `CONFLICT`), edit fields, resolve conflicts with resolution notes, approve/reject with audit trail in `approvals` and `requirement_history`. Approved requirements cannot be silently overwritten by AI re-analysis. | [`RequirementReviewPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/projects/RequirementReviewPanel.jsx) | [`review.py`](file:///d:/Brief-ready/backend/app/api/routes/review.py#L27-L73), [`review_service.py`](file:///d:/Brief-ready/backend/app/services/review_service.py#L50-L224) · 3 endpoints · `requirements`, `requirement_history`, `approvals`, `evidence_references` | **Fully implemented** |
| **Project-Type Checklists** | Built-in checklists for 9 project types (`Web Application`, `Mobile App`, `SaaS Platform`, `AI / Data Product`, `E-commerce`, `API / Backend Service`, `Internal Tool`, `UI/UX Redesign`, `Other`). Per-project enable/disable/required customization and live coverage computation (`COVERED`, `UNCLEAR`, `CONFLICT`, `MISSING`, `DISABLED`). | [`ChecklistPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/projects/ChecklistPanel.jsx) | [`review.py`](file:///d:/Brief-ready/backend/app/api/routes/review.py#L75-L96), [`ai_extraction.py`](file:///d:/Brief-ready/backend/app/services/ai_extraction.py#L23-L133) · 2 endpoints · `projects.checklist_json` | **Fully implemented** |
| **Client Questions Generator** | Automatically generates open questions from `MISSING`/`UNCLEAR` requirements and uncovered required checklist items (using e-commerce templates or generic fallback phrasing). Full manual CRUD for questions and answers. | [`ClientQuestionsPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/projects/ClientQuestionsPanel.jsx) | [`review.py`](file:///d:/Brief-ready/backend/app/api/routes/review.py#L98-L160), [`review_service.py`](file:///d:/Brief-ready/backend/app/services/review_service.py#L31-L47) · 5 endpoints · `client_questions` | **Fully implemented** |
| **Project Brief & PDF Export** | Synthesizes confirmed (human-approved only), unclear, missing, conflicting, excluded, and commitment items plus open questions and evidence quotes. Editable overview/objectives/timeline/notes, brief approval workflow, and binary PDF export via `fpdf2` (with Latin-1 punctuation sanitization). | [`ProjectBriefPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/projects/ProjectBriefPanel.jsx) | [`review.py`](file:///d:/Brief-ready/backend/app/api/routes/review.py#L162-L213), [`review_service.py`](file:///d:/Brief-ready/backend/app/services/review_service.py#L457-L794) · 4 endpoints · `project_briefs`, `approvals` | **Fully implemented** |

### 2.5 Meetings, Transcripts, Recording & AI Capabilities

| Feature | What It Does | Frontend | Backend / API / DB / External | Status |
|---|---|---|---|---|
| **Meeting Scheduling & Management** | Schedule/edit/delete meetings linked to a workspace, client (required on creation), and project. Optionally auto-creates a Google Calendar event with a Google Meet link and polls asynchronously until conference link is ready. | [`MeetingsPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/MeetingsPage.jsx), [`MeetingDetailPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/MeetingDetailPage.jsx), [`ScheduleMeetingModal.jsx`](file:///d:/Brief-ready/frontend/src/components/meetings/ScheduleMeetingModal.jsx) | [`meetings.py`](file:///d:/Brief-ready/backend/app/api/routes/meetings.py), [`meeting_service.py`](file:///d:/Brief-ready/backend/app/services/meeting_service.py) · 6 endpoints · `meetings` · Google Calendar v3 API (optional) | **Fully implemented** |
| **Google Calendar & Meet Integration** | OAuth 2.0 connection with CSRF state validation, offline refresh tokens, scope verification (`calendar.events` / `calendar`), calendar Meet event listing, completed Meet v2 `conferenceRecords` listing, and transcript import into `sources` + Gemini extraction. | [`GoogleMeetPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/GoogleMeetPage.jsx) | [`google_meet.py`](file:///d:/Brief-ready/backend/app/api/routes/google_meet.py), [`google_meet_service.py`](file:///d:/Brief-ready/backend/app/services/google_meet_service.py) · 7 endpoints · `google_oauth_tokens`, `sources` · Google OAuth/Calendar/Meet v2 | **Fully implemented** |
| **Chrome Extension Dual-Channel Recorder** | Manifest V3 extension capturing Google Meet tab audio (`Ch 0` = Client) and physical microphone (`Ch 1` = You) separately, keeping Meet playback audible via pass-through `AudioContext`, buffering 16 kHz stereo PCM16 in IndexedDB, explicit consent checkbox, persistent red `REC` badge, 11 visual states, duplicate-safe upload & retry. | [`chrome-extension/`](file:///d:/Brief-ready/chrome-extension) + [`ExtensionGuidePage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ExtensionGuidePage.jsx) | [`live.py`](file:///d:/Brief-ready/backend/app/api/routes/live.py#L102-L343) · `extension_pairing_codes`, `extension_tokens`, `meetings`, local `recordings/` | **Fully implemented** (not published on Chrome Web Store) |
| **Post-Meeting Local Faster-Whisper Transcription** | Asynchronous background daemon thread splits 16-bit stereo WAV via stdlib `wave` (no `ffmpeg` needed for WAV), runs RMS energy check to skip silent channels, loads pinned `small` model on CPU `int8` (or CUDA `float16`), writes `transcript_chunks` + `sources`, and triggers optional Gemini analysis. | [`MeetingDetailPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/MeetingDetailPage.jsx), [`SettingsPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/SettingsPage.jsx) | [`whisper_service.py`](file:///d:/Brief-ready/backend/app/services/whisper_service.py), [`whisper_bootstrap.py`](file:///d:/Brief-ready/backend/app/services/whisper_bootstrap.py), [`live.py`](file:///d:/Brief-ready/backend/app/api/routes/live.py) · `transcript_chunks`, `sources`, `meetings`, `job.json` | **Partially implemented** (WAV works reliably via stdlib `wave` + NumPy; non-WAV uploads `.mp3`/`.m4a`/`.webm`/`.ogg`/`.flac` hit a `PyAV` `av==19.1.0` `metadata_errors` incompatibility) |
| **Manual Transcript Import & Suggestion Approval Queue** | Upload `.txt`, `.docx`, or `.vtt` files (up to 5 MB) or paste raw text; SHA-256 content-hash & meeting-ref deduplication; preserves speakers & timestamps; runs Gemini to generate `pending` `transcript_suggestions`; explicit Approve creates real `Requirement`, `Task`, `Commitment` (or `decision`), or `ClientQuestion`. | [`ConversationInputPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ConversationInputPage.jsx), [`TranscriptImportPanel.jsx`](file:///d:/Brief-ready/frontend/src/components/meetings/TranscriptImportPanel.jsx) | [`transcripts.py`](file:///d:/Brief-ready/backend/app/api/routes/transcripts.py), [`transcript_parser.py`](file:///d:/Brief-ready/backend/app/services/transcript_parser.py), [`transcript_service.py`](file:///d:/Brief-ready/backend/app/services/transcript_service.py) · 7 endpoints · `sources`, `transcript_suggestions`, plus target entity tables | **Fully implemented** |
| **AI Requirement Extraction (Gemini)** | Sends project context, active checklist, and source text to Gemini REST `generateContent` endpoint (`temperature: 0.1`, `responseMimeType: application/json`), validates output with Pydantic, verifies verbatim quotes, and non-destructively upserts requirements. Skips gracefully when `GEMINI_API_KEY` is absent. | Triggered from Project Creation, Conversation Form, Sources tab, and Google Meet import | [`ai_extraction.py`](file:///d:/Brief-ready/backend/app/services/ai_extraction.py), `POST /api/projects/{id}/sources/{source_id}/analyze` · `requirements`, `evidence_references`, `requirement_history` | **Fully implemented** (requires external `GEMINI_API_KEY`) |
| **Legacy Live Streaming STT (Deepgram / WebSocket)** | `DeepgramNova3Provider` class and in-memory `MeetingLiveHub` remain in codebase, but WebSocket `/api/ws/...` routes were removed from `live.py` and `deepgram_*` fields were removed from `Settings`. | None | [`stt_provider.py`](file:///d:/Brief-ready/backend/app/services/stt_provider.py), `MeetingLiveHub` in [`live_transcription.py`](file:///d:/Brief-ready/backend/app/services/live_transcription.py#L129-L179) | **Broken or currently inactive** (legacy artifact; `create_stt_provider()` raises `AttributeError` on current `Settings`) |
| **AI Meeting Summaries (Dedicated Narrative Tab)** | Free-form prose meeting summary stored separately from requirements/suggestions. | Not implemented separately (summaries exist only as per-item `description`/`rationale`). | None | **Planned/not implemented** |
| **AI Chatbot / Interactive Assistant** | Conversational Q&A over project/meeting history. | Not present in repo. | None | **Planned/not implemented** |
| **Notifications (Email / Push / In-App Bell)** | Automated reminders for overdue tasks, upcoming meetings, or completed transcriptions. | Not present in repo (only inline UI banners & extension toolbar badges). | None | **Planned/not implemented** |
| **Extension Setup Guide & Privacy Policy Pages** | In-app installation walkthrough (`/help/extension`, `/extension` redirect), SHA-256 download metadata, troubleshooting guide, and `/privacy` disclosure page matching Chrome Web Store assets. | [`ExtensionGuidePage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ExtensionGuidePage.jsx), [`PrivacyPolicyPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/PrivacyPolicyPage.jsx) | Static public assets in `frontend/public/downloads/` and `frontend/public/images/extension/` | **Fully implemented** |
| **Automatic Sample Data Seeding** | Seeds realistic starter agency records (3 clients, 5 projects, 4 meetings, 5 requirements, 2 questions, 7 tasks, 4 milestones, 3 feedback items, 3 commitments, 6 suggestions) **only** when the workspace has 0 clients AND 0 projects. Never overwrites existing user data. | Visible automatically on fresh startup | [`sample_seed.py`](file:///d:/Brief-ready/backend/app/services/sample_seed.py), [`scripts/seed_sample_data.py`](file:///d:/Brief-ready/scripts/seed_sample_data.py), invoked in [`main.py`](file:///d:/Brief-ready/backend/app/main.py#L17-L22) | **Fully implemented** |
| **Orphaned Legacy Page (`ProjectHistoryPage.jsx`)** | File exists in `frontend/src/pages/` but is not imported anywhere; `/history` redirects to `/projects` in [`App.jsx`](file:///d:/Brief-ready/frontend/src/App.jsx#L152). | [`ProjectHistoryPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ProjectHistoryPage.jsx) | N/A | **Broken or currently inactive** (unused file) |

---

## 3. Complete Technology Stack

Versions below are verified from `backend/requirements.txt`, `frontend/package.json`, `chrome-extension/manifest.json`, and the local Windows runtime environment (Python `3.14.5`, Node `v24.14.0`, npm `11.9.0`).

### 3.1 Frontend

| Technology | Purpose | Where It Is Used | Why It Was Selected (Technical Rationale Inferred from Code) |
|---|---|---|---|
| **React `^18.3.1`** (`react`, `react-dom`) | Component-based SPA UI library | `frontend/src/main.jsx`, all pages & components | Mature ecosystem, fast declarative rendering for dense project tabs, stateful forms, and polling views without heavy framework overhead. |
| **JavaScript (ES Modules, JSX)** | Application language (`"type": "module"`) | `frontend/src/**` | Zero compile-step friction for rapid local iteration; TypeScript types are listed only as `@types/react` devDependencies. |
| **Vite `^6.0.5`** (`@vitejs/plugin-react`) | Dev server, HMR, `/api` reverse proxy, production bundler | [`frontend/vite.config.js`](file:///d:/Brief-ready/frontend/vite.config.js) | Instant startup and HMR; proxies `/api` directly to `http://127.0.0.1:8000` (with `ws: true`) to avoid CORS complexity in local dev. |
| **Tailwind CSS `^3.4.17` + PostCSS + Autoprefixer** | Utility-first styling & custom soft-matte design tokens | [`frontend/tailwind.config.js`](file:///d:/Brief-ready/frontend/tailwind.config.js), [`frontend/src/index.css`](file:///d:/Brief-ready/frontend/src/index.css) | Centralizes the muted neutral color palette (`#e9ebef` canvas, `#f4f5f7` surface, `#e2e5ea` sidebar, `#3b62b0` brand slate-blue) and smooth transitions consistently across 16 pages. |
| **React Router DOM `^7.1.1`** | Client-side routing & layout separation | [`frontend/src/App.jsx`](file:///d:/Brief-ready/frontend/src/App.jsx) | Cleanly isolates the public `/` `HomePage` (Topbar only) from the `/*` `WorkspaceShell` (Sidebar + Topbar). |
| **Lucide React `^0.468.0`** | Consistent outline icon set | All UI pages, Sidebar, TopBar, modals, panels | Lightweight tree-shakeable icons aligned with minimalist B2B SaaS aesthetics. |
| **Native Fetch API + React Hooks** | HTTP client & local state management | [`frontend/src/api/client.js`](file:///d:/Brief-ready/frontend/src/api/client.js) | Avoids Redux/Axios bundle overhead; one centralized `request()` wrapper parses FastAPI JSON error details uniformly. |

### 3.2 Backend

| Technology | Purpose | Where It Is Used | Why It Was Selected |
|---|---|---|---|
| **Python `3.14.5`** | Backend runtime | `backend/.venv` | Required for FastAPI, SQLAlchemy, Faster-Whisper, and stdlib audio/document parsing (`wave`, `zipfile`, `xml.etree`). |
| **FastAPI `>=0.115.0` (installed `0.168.3`)** | REST API framework & OpenAPI docs | [`backend/app/main.py`](file:///d:/Brief-ready/backend/app/main.py), `app/api/routes/*.py` | High performance, automatic Pydantic validation, dependency injection (`Depends(get_db)`), built-in `/docs` Swagger UI. |
| **Uvicorn `[standard]` `>=0.32.0` (installed `0.58.0`)** | ASGI web server | `start-dev.ps1`, root `package.json` | Lightweight, reload-enabled local server for FastAPI. |
| **Pydantic `>=2.10.0` (installed `2.14.4`)** | Request/response schemas & LLM JSON validation | `backend/app/schemas/*.py` | Strict type validation for both REST payloads and untrusted Gemini JSON outputs (`model_validate`). |
| **python-dotenv `>=1.0.1` (installed `1.2.4`)** | Environment variable loading | [`backend/app/core/config.py`](file:///d:/Brief-ready/backend/app/core/config.py) | Loads `backend/.env` deterministically with `override=True`. |
| **python-multipart `>=0.0.12` (installed `0.0.37`)** | Multipart file uploads | `live.py` (audio), `transcripts.py` (`.txt`/`.docx`/`.vtt`) | Required by FastAPI `UploadFile` and `Form(...)`. |
| **HTTPX `>=0.28.0` (installed `0.29.0`)** | Outbound HTTP client | `ai_extraction.py`, `google_meet_service.py` | Clean synchronous client with explicit timeouts and injectable `http_client` parameter for unit testing. |
| **fpdf2 `>=2.8.0` (installed `2.9.0`)** | Pure-Python PDF generation | [`review_service.py`](file:///d:/Brief-ready/backend/app/services/review_service.py#L678-L794) | Generates downloadable project briefs directly in memory without headless Chromium or native wkhtmltopdf binaries. |
| **Python stdlib (`wave`, `struct`, `hashlib`, `zipfile`, `xml.etree`, `threading`)** | Stereo WAV splitting, SHA-256 hashing, DOCX parsing, background threads | `whisper_service.py`, `transcript_parser.py`, `live_transcription.py` | Eliminates external binaries (`ffmpeg`, `python-docx`, Celery/Redis) on Windows developer laptops. |

### 3.3 Database & Storage

| Technology | Purpose | Where It Is Used | Why It Was Selected |
|---|---|---|---|
| **SQLite 3** | Primary relational database | `backend/briefready.db` | Zero-setup, single-file local database fitting the local-first, no-paid-cloud architecture. Foreign keys explicitly enabled via `PRAGMA foreign_keys=ON`. |
| **SQLAlchemy `>=2.0.36` (installed `2.1.10`)** | ORM & query builder | `backend/app/models/*.py`, `app/db/session.py`, all services | Declarative typed mappings (`Mapped[]`), parameterized queries, easy swap to PostgreSQL later if needed. |
| **Alembic `>=1.14.0` (installed `1.20.1`)** | Schema migrations | `backend/alembic/`, versions `0001`–`0004` | Tracks versioned schema evolution with safe SQLite batch table alterations. |
| **Local Filesystem** | Audio recordings, `job.json` state, Whisper model cache | `backend/recordings/meeting_{id}/`, `backend/models/whisper/` | Simple local persistence; both directories are gitignored so large binaries and private audio never enter Git. |
| **Browser IndexedDB** | Crash-safe PCM audio chunk buffer | [`chrome-extension/offscreen.js`](file:///d:/Brief-ready/chrome-extension/offscreen.js#L58-L132) | Survives long calls and upload failures; chunks are deleted only after backend confirms receipt. |

### 3.4 Artificial Intelligence & Speech Recognition

| Technology | Purpose | Where It Is Used | Why It Was Selected |
|---|---|---|---|
| **Faster-Whisper `==1.2.1`** | Local speech-to-text transcription | `whisper_service.py`, `whisper_bootstrap.py` | Pinned for reproducibility; runs offline after one-time model download, ~4× faster than original Whisper on CPU with built-in Silero VAD filtering (`vad_filter=True`). |
| **CTranslate2 `==4.9.4`** | Quantized Whisper inference runtime | Loaded by Faster-Whisper (`detect_compute_device`) | Enables CPU `int8` inference by default on laptops without GPUs, plus automatic CUDA `float16` when an NVIDIA GPU is present. |
| **NumPy `2.5.5` & ONNX Runtime `1.32.0` & Hugging Face Hub `2.8.0`** | PCM normalization, VAD runtime, one-time model download | Transitive deps of Faster-Whisper; `whisper_service.py` uses NumPy directly | `_load_wav_as_float32()` converts stereo-split mono WAV to `float32` NumPy arrays to bypass PyAV `av==19.1.0` breakage. `HF_HUB_DISABLE_XET=1` prevents Windows stalled downloads. |
| **Google Gemini REST API (`generateContent`)** | Requirement & transcript suggestion extraction | `ai_extraction.py`, `transcript_service.py` | Native JSON mode (`responseMimeType: "application/json"`), low-temperature structured output, generous context window for full transcripts. (Model config note: see Appendix B.) |

### 3.5 Browser Extension & Third-Party Integrations

| Technology | Purpose | Where It Is Used | Why It Was Selected |
|---|---|---|---|
| **Chrome Manifest V3 (`tabCapture`, `offscreen`, `activeTab`, `storage`, `tabs`)** | Dual-channel Google Meet audio capture | `chrome-extension/` | Required modern Chrome extension standard; offscreen document keeps Web Audio & IndexedDB alive while popup closes. |
| **Web Audio API (`AudioContext`, `AudioWorkletNode`, `ChannelMerger`)** | Real-time stereo channel separation, RMS telemetry, speaker pass-through | `offscreen.js`, `dual-channel-worklet.js` | Keeps remote Meet tab audio audible while recording left (`Client`) and right (`You`) channels cleanly at 16 kHz PCM16. |
| **Google OAuth 2.0 + Calendar API v3 + Meet API v2** | Connect Workspace account, schedule Meet links, list/import completed Meet transcripts | `google_meet_service.py` | Official Google APIs for Meet link provisioning and optional transcript retrieval with offline refresh tokens. |

### 3.6 DevOps, Scripts & Tooling

| Technology | Purpose | Where It Is Used | Notes |
|---|---|---|---|
| **PowerShell / Batch scripts** | One-command Windows setup & dev launcher | `setup.bat`, `setup.ps1`, `start-dev.bat`, `start-dev.ps1` | Tailored for a 4-developer Windows team. |
| **Python helper scripts** | Model download, DB seeding, extension ZIP builder | `scripts/setup_whisper.py`, `scripts/seed_sample_data.py`, `scripts/build_extension_zip.py` | Reproducible packaging with SHA-256 checksums. |
| **Pytest `9.2.0`** | Backend unit & integration test suite | `backend/pytest.ini`, `backend/tests/` | Isolated temp SQLite DBs per test. |
| **Docker / CI/CD / Cloud Hosting** | Containerization, GitHub Actions, cloud deployment | **Not present** | Intentionally omitted — BriefReady is currently strictly local-first (no paid cloud hosting). |

---

## 4. Complete System Architecture

### 4.1 High-Level System Architecture

```mermaid
flowchart TB
    subgraph UserBrowser["User Machine - Chrome Browser"]
        UI["BriefReady Web App (React 18 + Vite 6 :5173)"]
        EXT["Chrome Extension MV3 (popup + service worker + offscreen)"]
        IDB["IndexedDB (BriefReadyRecordingsDB)"]
        MEET["Google Meet Tab (meet.google.com)"]
        MIC["Physical Microphone"]
        EXT --- IDB
        MEET -->|"tabCapture stream (Ch 0)"| EXT
        MIC -->|"getUserMedia stream (Ch 1)"| EXT
    end

    subgraph LocalBackend["User Machine - Local Backend (:8000)"]
        API["FastAPI Application (95 REST routes under /api)"]
        SVC["Domain Services (pm, project, review, meeting, transcript, google_meet)"]
        WHISPER["Local Faster-Whisper Worker (daemon thread + CTranslate2 int8/fp16)"]
        BOOT["Model Bootstrap (whisper_bootstrap.py)"]
        DB[("SQLite DB (backend/briefready.db - 25 tables)")]
        REC[("Local Recordings (backend/recordings/ + job.json)")]
        MODELS[("Whisper Model Cache (backend/models/whisper/small)")]

        API --> SVC
        SVC --> DB
        API --> WHISPER
        WHISPER --> REC
        WHISPER --> BOOT
        BOOT --> MODELS
        WHISPER --> DB
    end

    subgraph ExternalAPIs["External APIs (Optional - Internet Required)"]
        GEMINI["Google Gemini API (generativelanguage.googleapis.com)"]
        GOAUTH["Google OAuth 2.0 (accounts/oauth2.googleapis.com)"]
        GCAL["Google Calendar API v3"]
        GMEET["Google Meet REST API v2"]
        HF["Hugging Face Hub (one-time Whisper model download)"]
    end

    UI <-->|"HTTP JSON via Vite proxy /api"| API
    EXT <-->|"HTTP + Bearer br_ext_* token"| API
    EXT -->|"Multipart stereo WAV upload"| API
    SVC -->|"Text transcript only (if GEMINI_API_KEY set)"| GEMINI
    SVC <-->|"OAuth code / token refresh"| GOAUTH
    SVC <-->|"Create/list Meet events"| GCAL
    SVC -->|"List records & fetch transcripts"| GMEET
    BOOT -.->|"First setup only"| HF
```

### 4.2 Frontend–Backend–Database Communication

```mermaid
flowchart LR
    PAGE["React Page / Panel Component"] --> CLIENT["frontend/src/api/client.js"]
    CLIENT -->|"fetch('/api/...')"| PROXY["Vite Dev Proxy (:5173 -> :8000)"]
    PROXY --> ROUTER["FastAPI APIRouter (/api prefix, 10 route modules)"]
    ROUTER --> DEP["Depends(get_db) -> SQLAlchemy SessionLocal"]
    ROUTER --> SERVICE["Service Layer (backend/app/services/*.py)"]
    SERVICE --> ORM["SQLAlchemy 2.0 ORM Models (24 classes)"]
    ORM --> PRAGMA["SQLite Engine (PRAGMA foreign_keys=ON)"]
    PRAGMA --> FILE[("backend/briefready.db")]
    ROUTER -->|"Pydantic response_model JSON"| CLIENT
    CLIENT --> PAGE
```

### 4.3 AI Processing Architecture

```mermaid
flowchart TD
    SRC["Saved Source Text (manual / pasted / .txt / .docx / .vtt / Google Meet / Faster-Whisper)"]
    CHOICE{"Extraction Path"}
    KEY{"GEMINI_API_KEY configured?"}
    SKIP["Return status='skipped' (preserve source/transcript locally)"]

    REQ_PROMPT["_build_gemini_prompt() (Project Context + Checklist + Rules)"]
    TR_PROMPT["_build_transcript_prompt() (7 suggestion types + Rules)"]
    CALL["_call_gemini_raw_json() (POST generateContent, temp=0.1, JSON mode)"]
    VALID{"Pydantic Validation (GeminiExtractionOutput / GeminiTranscriptExtractionOutput)"}
    FAIL["Return status='failed' (preserve raw source)"]

    VERIFY["verify_quotation_in_source() (exact -> case-insensitive -> normalized whitespace)"]
    REQ_UPSERT["_persist_extracted_requirements() (preserves human-approved rows; logs RequirementHistory)"]
    SUG_SAVE["Save TranscriptSuggestion rows (approval_status='pending' only)"]
    HUMAN{"Human Review in UI"}
    APPROVE["Explicit Approve -> creates Requirement / Task / Commitment / Decision / ClientQuestion"]
    DISMISS["Dismiss -> marks dismissed without altering project records"]

    SRC --> CHOICE
    CHOICE -->|"Requirement Analysis"| KEY
    CHOICE -->|"Transcript Extraction"| KEY
    KEY -->|"No"| SKIP
    KEY -->|"Yes"| REQ_PROMPT
    KEY -->|"Yes"| TR_PROMPT
    REQ_PROMPT --> CALL
    TR_PROMPT --> CALL
    CALL --> VALID
    VALID -->|"Error"| FAIL
    VALID -->|"OK"| VERIFY
    VERIFY --> REQ_UPSERT
    VERIFY --> SUG_SAVE
    SUG_SAVE --> HUMAN
    HUMAN -->|"Approve"| APPROVE
    HUMAN -->|"Dismiss"| DISMISS
```

### 4.4 Authentication & Google OAuth 2.0 Flow

BriefReady has **two distinct auth mechanisms**: (1) **Chrome Extension Bearer tokens** for local extension-to-backend requests, and (2) **Google OAuth 2.0** for connecting Google Calendar & Meet. The web UI itself currently has no login screen.

```mermaid
sequenceDiagram
    actor User
    participant UI as BriefReady Web UI (:5173)
    participant API as FastAPI Backend (:8000)
    participant Google as Google OAuth 2.0
    participant DB as SQLite (briefready.db)

    Note over User,DB: Google Workspace OAuth 2.0 Flow
    User->>UI: Click "Connect Google Workspace"
    UI->>API: GET /api/integrations/google-meet/auth-url
    API->>API: Generate CSRF state token (in-memory _PENDING_STATES, 10m TTL)
    API-->>UI: { auth_url }
    UI->>Google: Browser redirect to accounts.google.com
    User->>Google: Approve scopes (calendar.events, meetings.space.readonly, email, profile)
    Google->>API: GET /api/integrations/google-meet/callback?code=...&state=...
    API->>API: verify_and_consume_state(state)
    API->>Google: POST oauth2.googleapis.com/token (exchange code)
    Google-->>API: access_token, refresh_token, expires_in, scope
    API->>Google: GET userinfo (email, name)
    API->>DB: Upsert GoogleOAuthToken (workspace_id, provider='google_meet')
    API-->>UI: 302 Redirect /integrations/google-meet?connected=1

    Note over User,DB: Chrome Extension Pairing Flow
    User->>UI: Click "Generate Pairing Code"
    UI->>API: POST /api/extension/pairing-code
    API->>DB: Insert ExtensionPairingCode (6-char, 10m TTL)
    API-->>UI: { code, expires_at }
    User->>API: Extension submits POST /api/extension/pair { code, label }
    API->>DB: Verify unused/unexpired, store SHA-256 hash in ExtensionToken
    API-->>User: Return raw token br_ext_* (shown once)
```

### 4.5 Post-Meeting Audio Processing Workflow

```mermaid
flowchart TD
    A["User on Google Meet tab opens BriefReady Extension popup"] --> B{"Paired + Meet tab + Meeting selected + Consent checked?"}
    B -->|"No"| B1["Show exact blocking state (11 explicit UI states)"]
    B -->|"Yes"| C["Click Start Recording (user gesture)"]
    C --> D["chrome.tabCapture.getMediaStreamId + Offscreen Document"]
    D --> E["AudioContext Pass-Through keeps Meet speakers audible"]
    D --> F["AudioWorklet merges Ch 0 (Meet Tab) & Ch 1 (Mic) @ 16 kHz Int16 PCM"]
    F --> G["Stream 256 ms PCM chunks into IndexedDB (BriefReadyRecordingsDB)"]
    G --> H["User clicks Stop Recording (or tab closes)"]
    H --> I["Flush worklet, close media tracks, assemble RIFF/WAVE stereo .wav"]
    I --> J["POST /api/extension/meetings/{id}/upload-recording (with client_upload_id)"]
    J -->|"Network Error"| K["Keep chunks in IndexedDB -> Retry Upload available"]
    J -->|"200 OK"| L["Clear IndexedDB chunks; backend checks dedupe & saves WAV to recordings/meeting_{id}/"]
    L --> M["Daemon thread runs Faster-Whisper (whisper_service.py)"]
    M --> N["Split stereo WAV via stdlib wave (Ch 0=Client, Ch 1=You)"]
    N --> O["RMS energy check skips silent channels"]
    O --> P["Load cached model (CPU int8 / CUDA fp16) & transcribe with vad_filter=True"]
    P --> Q["Persist TranscriptChunk rows + assemble timestamped Source"]
    Q --> R{"GEMINI_API_KEY configured & run_gemini=true?"}
    R -->|"Yes"| S["Run extract_suggestions_for_source() -> pending TranscriptSuggestions"]
    R -->|"No"| T["Skip Gemini cleanly; transcript preserved locally"]
    S --> U["UI & Extension poll status -> Completed (review & approve)"]
    T --> U
```

### 4.6 Error-Handling Mechanisms

- **Backend REST errors:** Services raise typed Python exceptions (`ValueError`, `FileExistsError`, `FileNotFoundError`, `PermissionError`, `RuntimeError`) mapped in routes to standard FastAPI `HTTPException` codes (`400`, `401`, `403`, `404`, `409`, `502`).
- **AI failures:** Missing `GEMINI_API_KEY` returns `status="skipped"`; invalid JSON, Pydantic validation failures, or HTTP errors return `status="failed"` with clear message while preserving the raw transcript/source.
- **Upload & transcription recovery:** Chrome extension retains PCM chunks in IndexedDB if upload fails; backend prevents duplicate uploads via `client_upload_id`; failed transcription jobs record exact errors in `job.json` and expose `Retry Transcription` endpoints without losing the saved WAV file.
- **Whisper bootstrap failures:** Checks disk space before downloading (`WHISPER_MIN_DISK_MB=1500` or `1.6x` estimated model size), disables Xet stalling on Windows (`HF_HUB_DISABLE_XET=1`), persists `.model_status.json`, and returns actionable retry errors.
- **Frontend:** Centralized `api/client.js` extracts `errorData.detail`, displays dismissible `AlertBanner`s, and degrades topbar status pill to `Offline` if `/api/health` fails.

---

## 5. End-to-End User Workflow

### 5.1 User Journey Flowchart

```mermaid
flowchart LR
    S1["1. Open Home (/) or Workspace (/overview)"] --> S2["2. Review / Create Clients (/clients)"]
    S2 --> S3["3. Create or Open Project (/projects/:id)"]
    S3 --> S4["4. Schedule Meeting (+ Google Meet link) or Import Notes/Transcript"]
    S4 --> S5["5. Pair Chrome Extension & Join Google Meet"]
    S5 --> S6["6. Confirm Consent & Record Dual-Channel Audio"]
    S6 --> S7["7. Stop Recording -> Auto-Upload Stereo WAV"]
    S7 --> S8["8. Background Faster-Whisper Transcription"]
    S8 --> S9["9. Optional Gemini Analysis (Requirements / Suggestions)"]
    S9 --> S10["10. Human Review: Approve / Dismiss / Resolve Conflicts"]
    S10 --> S11["11. Updated Project Tasks, Decisions, Questions, Brief & PDF"]
```

### 5.2 Complete Sequence Diagram (Meeting → Brief)

```mermaid
sequenceDiagram
    actor Freelancer
    participant Web as BriefReady Web App
    participant Ext as Chrome Extension
    participant API as FastAPI Backend
    participant Whisper as Faster-Whisper Thread
    participant Gemini as Google Gemini API
    participant DB as SQLite DB

    Freelancer->>Web: Create Client & Project
    Web->>API: POST /api/clients & POST /api/projects
    API->>DB: Save Client & Project (+ ActivityEvent)
    Freelancer->>Web: Schedule Meeting (optional Google Meet link)
    Web->>API: POST /api/meetings
    API->>DB: Save Meeting row
    Freelancer->>Ext: Open Meet tab, select meeting, confirm consent, Start Recording
    Note over Ext: Captures Ch 0 (Meet tab) & Ch 1 (Mic) into IndexedDB
    Freelancer->>Ext: Stop Recording
    Ext->>API: POST /api/extension/meetings/{id}/upload-recording (Bearer token)
    API->>DB: Set transcription_status='queued', stt_provider='faster-whisper'
    API->>Whisper: Spawn daemon thread whisper-meeting-{id}
    API-->>Ext: 200 { status: 'queued', progress: 5 }
    Whisper->>Whisper: Split stereo WAV, RMS check, transcribe Ch 0 & Ch 1
    Whisper->>DB: Save TranscriptChunk rows & assemble Source
    opt GEMINI_API_KEY configured
        Whisper->>Gemini: POST generateContent (text transcript)
        Gemini-->>Whisper: Structured JSON suggestions
        Whisper->>DB: Verify verbatim quotes & insert pending TranscriptSuggestion rows
    end
    Whisper->>DB: Mark meeting completed + update job.json (progress: 100)
    Ext->>API: GET /api/extension/meetings/{id}/status (polling 2s)
    Web->>API: GET /api/meetings/{id}/transcript
    Freelancer->>Web: Approve / Dismiss Suggestions
    Web->>API: POST /api/transcripts/suggestions/{id}/approve
    API->>DB: Create official Requirement / Task / Commitment / Decision / ClientQuestion
    Freelancer->>Web: Review Checklist, Client Questions & Export Brief PDF
    Web->>API: GET /api/projects/{id}/brief/pdf
    API-->>Web: application/pdf binary download
```

---

## 6. Meeting Audio and Transcription Pipeline

BriefReady explicitly prioritizes **post-meeting local transcription** over live streaming transcription. The full verified pipeline is:

`Google Meet → Dual-Channel Audio Capture → IndexedDB Buffer → Stereo WAV Finalization → Multipart Upload → Background Daemon Thread → Stdlib Stereo Split → Faster-Whisper Local STT → TranscriptChunk & Source Persistence → Optional Gemini Analysis → Human Approval → Official Project Records`

### 6.1 Audio Capture (Chrome Extension MV3)

- **Files:** [`chrome-extension/background.js`](file:///d:/Brief-ready/chrome-extension/background.js), [`chrome-extension/offscreen.js`](file:///d:/Brief-ready/chrome-extension/offscreen.js), [`chrome-extension/dual-channel-worklet.js`](file:///d:/Brief-ready/chrome-extension/dual-channel-worklet.js)
- **User Gesture & Consent:** Recording starts only after clicking **Start Recording** while focused on an `https://meet.google.com/...` tab with a paired token, selected meeting, and checked participant consent box.
- **Channel Mapping:**
  - **Channel 0 (Left):** Google Meet tab audio (`chrome.tabCapture.getMediaStreamId` → `getUserMedia` with `chromeMediaSource: "tab"`). Routed back through a dedicated `playbackCtx` to speakers so Meet audio remains audible.
  - **Channel 1 (Right):** Physical microphone (`getUserMedia` with echo cancellation, noise suppression, auto gain control). Loopback devices (`stereo mix`, `what u hear`, `vb-audio`, `loopback`, etc.) are automatically skipped.
- **Audio Format & Buffering:** `DualChannelDiagnosticProcessor` (`AudioWorkletProcessor`) downsamples to **16 kHz, 16-bit signed little-endian interleaved stereo PCM** (`4096` frames / ~256 ms / ~16 KB per chunk) and persists chunks into IndexedDB (`BriefReadyRecordingsDB`, store `chunks`).
- **Telemetry:** Emits RMS/peak metrics every ~150 ms for genuine level meters in the popup — zero simulated levels.
- **Finalization:** On Stop (or Meet tab close / track end), flushes remaining PCM frames, stops all media tracks, prepends a 44-byte RIFF/WAVE header, builds a `Blob` (`audio/wav`), and sends it via `FormData` with `client_upload_id = recordingId`.
- **Crash/Failure Safety:** IndexedDB chunks are deleted **only after** the backend responds HTTP 2xx.

### 6.2 Transfer, Storage & Deduplication

- **Endpoints:**
  - `POST /api/extension/meetings/{meeting_id}/upload-recording` (requires `Authorization: Bearer br_ext_...`)
  - `POST /api/meetings/{meeting_id}/upload-recording` (web UI direct upload)
- **Validation ([`whisper_service.py`](file:///d:/Brief-ready/backend/app/services/whisper_service.py#L186-L255)):**
  - Allowed extensions: `.wav`, `.mp3`, `.m4a`, `.webm`, `.ogg`, `.flac`.
  - Max size: `MAX_RECORDING_UPLOAD_MB` (default `500` MB). Minimum size: `64` bytes.
  - Idempotency key: `client_upload_id` (falls back to first 24 hex chars of SHA-256 of bytes). If a job with the same `client_upload_id` is already `queued`, `processing`, or `completed`, returns `duplicate: true` without overwriting or re-queueing.
- **Storage Layout:**
  - Audio file: `backend/recordings/meeting_{meeting_id}/recording_{upload_id[:16]}{ext}`
  - Job state metadata: `backend/recordings/meeting_{meeting_id}/job.json` (protected by `threading.RLock()`).
  - Temporary split mono WAVs: OS temp dir (`br_whisper_{meeting_id}_*`), cleaned up in `finally` block via `shutil.rmtree`.

### 6.3 Model Bootstrap & Local Execution

- **Files:** [`backend/app/services/whisper_bootstrap.py`](file:///d:/Brief-ready/backend/app/services/whisper_bootstrap.py), [`scripts/setup_whisper.py`](file:///d:/Brief-ready/scripts/setup_whisper.py)
- **Defaults:** `WHISPER_MODEL=small` (~465 MB; verified on disk at `463.7 MB` in `backend/models/whisper/small`), `WHISPER_DEVICE=auto`, `WHISPER_COMPUTE_TYPE=int8`, `WHISPER_MIN_DISK_MB=1500`.
- **Hardware Detection:** Checks `ctranslate2.get_cuda_device_count() > 0` for `auto`/`cuda` (uses `cuda` + `float16`), otherwise falls back cleanly to `cpu` + `int8`.
- **Download Resilience:** Sets `HF_HUB_DISABLE_XET=1` and `HF_HUB_DISABLE_SYMLINKS_WARNING=1` to avoid Windows `huggingface_hub` Xet stalls. Verifies `model.bin` exists and exceeds 1 MB before marking `ready`. Supports non-blocking trigger via `POST /api/transcription/model/prepare`.
- **Git Policy:** `backend/models/`, `models/`, `*.bin`, `*.onnx`, and `backend/recordings/` are all excluded in [`.gitignore`](file:///d:/Brief-ready/.gitignore#L56-L64).

### 6.4 Channel Splitting, Transcription & Persistence

- **Stereo Split (`split_stereo_wav_to_mono`):** For 16-bit 2-channel `.wav` files, uses Python stdlib `wave` + `struct` to separate `channel_0_client.wav` (`Client`) and `channel_1_you.wav` (`You (Freelancer)`) with **zero `ffmpeg` dependency**.
- **Silence Gate (`_has_audio_energy`):** Computes RMS over mono WAV samples (threshold `120.0` int16 units) so silent channels are skipped instead of causing Whisper hallucinations.
- **PyAV Bypass (`_load_wav_as_float32`):** For 16 kHz 16-bit mono PCM WAV, reads samples directly into normalized `float32` NumPy arrays before calling `model.transcribe(audio_input, vad_filter=True)`.
- **Known Non-WAV Limitation:** Non-WAV uploads (`.mp3`, `.m4a`, `.webm`, `.ogg`, `.flac`) fall back to passing the file path to `faster-whisper`, which invokes PyAV. With `av==19.1.0` installed alongside `faster-whisper==1.2.1`, PyAV removed the `metadata_errors` keyword argument, causing a `TypeError` on non-WAV decoding.
- **Background Worker & Persistence (`_run_transcription_worker`):**
  - Runs in a Python daemon `threading.Thread` (`whisper-meeting-{meeting_id}`) tracked in the in-memory `_active_threads` dict.
  - Sorts utterances chronologically `(start_ms, channel)`, replaces previous `transcript_chunks` for that meeting, sets `provider="faster-whisper"`.
  - Formats transcript lines as `[MM:SS] Speaker: text` (or `[HH:MM:SS] Speaker: text`) and creates/updates a `Source` record (`source_type="manual_transcript"`, `file_format="whisper"`, `external_ref="whisper-meeting:{id}:{upload_id}"`).
  - Logs an `ActivityEvent` (`transcript_completed`).
  - If `run_gemini=True`, runs `transcript_service.extract_suggestions_for_source()`. If Gemini fails, logs a warning, marks `gemini_status="failed"`, and still marks transcription `completed` so the transcript is preserved.

### 6.5 Error Handling & Long Recordings

- **Missing `faster-whisper`:** Marks job `failed` (`stage="missing_dependency"`) while preserving the uploaded audio so clicking **Retry Transcription** works immediately after installation.
- **In-process restart caveat:** Because background jobs run in daemon threads and `_active_threads` lives in memory, restarting Uvicorn mid-transcription interrupts the job; the WAV remains on disk and can be retried.
- **Manual Transcript Import Parallel Path:** `.txt`, `.docx` (ZIP + `word/document.xml` parsing), and `.vtt` (WebVTT cue & `<v Speaker>` voice tag parsing) files up to 5 MB can be imported via [`transcript_parser.py`](file:///d:/Brief-ready/backend/app/services/transcript_parser.py) without running Whisper.

---

## 7. AI Implementation and Intelligence

### 7.1 Provider, Configuration & Shared HTTP Helper

- **Provider:** Google Gemini REST API (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`).
- **Configured Model:**
  - `backend/app/core/config.py` line 39 defaults `GEMINI_MODEL` to `"gemini-3.5-flash-lite"`.
  - `.env.example` / `backend/.env.example` set `GEMINI_MODEL=gemini-2.5-flash`.
  - `ai_extraction.py` line 536 and `transcript_service.py` line 140 use fallback `"gemini-2.5-flash"` if `settings.gemini_model` is empty.
  - **Note:** This discrepancy should be reconciled (see Appendix B).
- **Generation Parameters (`_call_gemini_raw_json`):** `temperature: 0.1`, `responseMimeType: "application/json"`, `timeout=60.0` seconds. Passes `GEMINI_API_KEY` as query parameter `params={"key": api_key}`.
- **Fence Stripping:** `_strip_json_fences()` strips accidental ```` ```json ```` markdown wrappers before `json.loads()`.
- **Graceful Degradation:** When `GEMINI_API_KEY` is blank, returns `AnalysisResultSummary(status="skipped", ...)` without failing the upload or import.

### 7.2 Capability 1: Structured Requirement Extraction (`ai_extraction.py`)

- **Trigger:** Project creation with initial conversation, adding a source, `POST /api/projects/{project_id}/sources/{source_id}/analyze`, or Google Meet transcript import.
- **Prompt Inputs:** Project name, type, description, source title/type/participants, active enabled checklist items, and full `source.raw_content`.
- **Output Schema (`GeminiExtractionOutput`):** Array of `ExtractedRequirementItem`:
  - `requirement_id`, `title`, `description`, `category`, `priority`
  - `status`: `"STATED" | "UNCLEAR" | "MISSING" | "CONFLICT"`
  - `confidence_score`: `0.0–1.0`
  - `explanation`, `actor_type` (`client_request | developer_commitment | shared_constraint | unspecified`), `polarity` (`requirement | exclusion | negation | correction`)
  - `checklist_field`, `previous_statement`, `exact_quotation`, `speaker`, `timestamp`
- **Quote Verification (`verify_quotation_in_source`):**
  1. `MISSING` checklist gaps auto-verify as `"Absent from source (checklist gap)"`.
  2. Exact substring match → verified with character `start_offset` / `end_offset`.
  3. Case-insensitive exact match → verified with offsets.
  4. Whitespace-normalized regex match (min length 8) → verified with offsets.
  5. Otherwise `is_verified = False`, and an `[Evidence verification warning...]` note is appended to `explanation`.
- **Non-Destructive Upsert:** Matches existing requirements by `code`, then `checklist_field`, then `title`. If `matched.approval_status == "approved"`, **preserves** the approved scope and writes a `requirement_history` row with `change_type="ai_reanalysis_proposal"`.

### 7.3 Capability 2: Transcript Action & Suggestion Extraction (`transcript_service.py`)

- **Trigger:** Transcript import (`.txt`, `.docx`, `.vtt`, pasted), post-meeting Faster-Whisper completion, or `POST /api/transcripts/{source_id}/extract`.
- **Output Schema (`GeminiTranscriptExtractionOutput`):** Array of `GeminiSuggestionItem` across 7 types:
  - `requirement` → on approval creates `Requirement` (`TR-{id:03d}`, `approved`) + `EvidenceReference` + `RequirementHistory`.
  - `action_item`, `deliverable`, `deadline` → on approval creates `Task` (parses ISO `YYYY-MM-DD` due dates only; never invents dates).
  - `decision` → on approval creates `Commitment(kind="decision")`.
  - `commitment` → on approval creates `Commitment(kind="commitment")`.
  - `unresolved_question` → on approval creates `ClientQuestion(status="open")`.
- **Re-Extraction Safety:** Only deletes `pending` suggestions before inserting new ones; preserves previously `approved` or `dismissed` items by matching `(suggestion_type, title.lower(), exact_quotation.lower())`.

### 7.4 Capability 3: Rule-Based Client Questions & Checklist Coverage (`review_service.py`)

- **Not LLM-based:** `generate_client_questions()` uses deterministic Python templates (`QUESTION_TEMPLATES` for E-commerce fields + fallback phrasing) driven by `MISSING`/`UNCLEAR` requirements and required uncovered checklist items.

### 7.5 Security, Token & Cost Considerations

- **No chunking / context window truncation:** The entire `source.raw_content` is interpolated directly into a single prompt string. Very long multi-hour transcripts may approach model token limits or latency timeouts (`60s`).
- **Prompt injection exposure:** Raw client transcript text is placed inside triple-quote delimiters inside the user prompt. Structured Pydantic validation and mandatory human approval reduce blast radius, though adversarial transcripts could influence extracted suggestions.
- **API key handling:** Key is read from `backend/.env` (`GEMINI_API_KEY`) and never returned to the frontend (`GET /api/transcription/config` exposes only `gemini_configured: bool`). Passing the key in the URL query string (`?key=...`) is standard for Gemini REST API, though header-based `x-goog-api-key` is preferred to avoid query-string logging in proxies.

### 7.6 Functional vs. Unimplemented AI Capabilities

| Capability | Status |
|---|---|
| Atomic requirement extraction + quote verification | **Functional** (external Gemini API) |
| Transcript suggestion extraction (7 types) + approval mapping | **Functional** (external Gemini API) |
| Local speech-to-text transcription (Faster-Whisper) | **Functional** for WAV (non-WAV blocked by PyAV version mismatch) |
| Rule-based checklist gap questions | **Functional** (deterministic Python) |
| Narrative meeting summaries | **Not implemented** |
| Conversational AI chatbot / RAG over projects | **Not implemented** |

---

## 8. Backend API Documentation

All routes are mounted under `/api` in [`backend/app/api/router.py`](file:///d:/Brief-ready/backend/app/api/router.py) across **10 router modules** (**95 REST endpoints total**, zero active WebSocket routes).

**Global Conventions:**
- **API Versioning:** Unversioned (`/api/...`).
- **Root Metadata:** `GET /` (outside `/api`) returns `{ name, version, docs, health }`.
- **Interactive Docs:** Swagger UI at `/docs`, ReDoc at `/redoc`, OpenAPI schema at `/openapi.json`.
- **Validation:** Pydantic v2 schemas validate path/query/body parameters (returns HTTP `422` on schema errors).
- **Web UI Auth:** None (single local workspace; all non-extension endpoints trust localhost caller).
- **Extension Auth:** `Authorization: Bearer br_ext_...` validated via SHA-256 hash lookup in `extension_tokens` (`revoked_at IS NULL`).

### 8.1 Health & Dashboard (3 endpoints)

| Method | Endpoint | Purpose | Auth | Request | Response | DB Ops | Dependencies |
|---|---|---|---|---|---|---|---|
| `GET` | `/api/health` | API & DB health check | None | — | `HealthResponse` (`status`, `service`, `version`, `database`, `timestamp`) | `SELECT 1` | SQLAlchemy |
| `GET` | `/api/dashboard/stats` | Legacy brief/extraction stats | None | — | `DashboardStats` | Count `projects`, `sources`, `requirements`, `approvals` | `project_service` |
| `GET` | `/api/dashboard/overview` | Main `/overview` dashboard payload | None | — | `{ metrics, upcoming_deadlines, tasks_requiring_attention, upcoming_meetings, recent_activity }` | Aggregates across 7 tables | `workspace_service` |

### 8.2 Clients (6 endpoints — `clients.py`)

| Method | Endpoint | Purpose | Auth | Request | Response | DB Ops | Dependencies |
|---|---|---|---|---|---|---|---|
| `GET` | `/api/clients` | List/search workspace clients | None | `?search=` | `List[ClientSummary]` | Read `clients`, aggregate `projects`, `client_feedback` | `pm_service` |
| `POST` | `/api/clients` | Create client | None | `ClientCreate` | `201 ClientSummary` | Insert `clients`, `activity_events` | `pm_service` |
| `GET` | `/api/clients/{client_id}` | Full client detail | None | — | `ClientDetail` | Read `clients`, `projects`, `tasks`, `client_feedback`, `requirements`, `project_links`, `activity_events` | `pm_service` |
| `PATCH` | `/api/clients/{client_id}` | Update client | None | `ClientUpdate` | `ClientSummary` | Update `clients`, insert `activity_events` | `pm_service` |
| `DELETE` | `/api/clients/{client_id}` | Delete client | None | — | `MessageResponse` | Delete `clients`, insert `activity_events` | `pm_service` |
| `POST` | `/api/clients/{client_id}/links` | Add client-level link | None | `ProjectLinkCreate` | `201 ProjectLinkResponse` | Insert `project_links`, `activity_events` | `pm_service` |

### 8.3 Projects & Sources (8 endpoints — `projects.py`)

| Method | Endpoint | Purpose | Auth | Request | Response | DB Ops | Dependencies |
|---|---|---|---|---|---|---|---|
| `GET` | `/api/projects` | List/filter projects with counts | None | `?search&project_type&client_id&status&priority` | `List[ProjectSummary]` | Read `projects`, group counts across 6 tables | `project_service` |
| `POST` | `/api/projects` | Create project (+ optional initial source & AI extraction) | None | `ProjectCreate` | `201 ProjectDetail` | Insert `projects`, optional `sources`, `activity_events` | `project_service`, `ai_extraction` |
| `GET` | `/api/projects/{project_id}` | Full project detail | None | — | `ProjectDetail` | Load `projects`, `sources`, `requirements`, `questions`, `approvals`, PM counts | `project_service` |
| `PATCH` | `/api/projects/{project_id}` | Update project metadata | None | `ProjectUpdate` | `ProjectDetail` | Update `projects`, insert `activity_events` | `project_service` |
| `DELETE` | `/api/projects/{project_id}` | Delete project (cascades children) | None | — | `MessageResponse` | Delete `projects` | `project_service` |
| `GET` | `/api/projects/{project_id}/sources` | List project sources | None | — | `List[SourceResponse]` | Read `sources` | `project_service` |
| `POST` | `/api/projects/{project_id}/sources` | Save conversation/source (+ optional AI extraction) | None | `SourceCreate` | `201 SourceResponse` (`409` dup `external_ref`) | Insert `sources`, `activity_events` | `project_service`, `ai_extraction` |
| `POST` | `/api/projects/{project_id}/sources/{source_id}/analyze` | Run/re-run Gemini requirement extraction | None | — | `AnalysisResultSummary` | Upsert `requirements`, insert `evidence_references`, `requirement_history` | `ai_extraction`, Gemini API |

### 8.4 Project Management & Workspace (27 endpoints — `pm.py`)

| Method | Endpoint | Purpose | Auth | Request / Query | Response | DB Models |
|---|---|---|---|---|---|---|
| `GET` | `/api/workspace` | Get active workspace & members | None | — | `WorkspaceResponse` | `workspaces`, `workspace_members`, `users` |
| `PATCH` | `/api/workspace` | Update workspace name/type | None | `WorkspaceUpdate` | `WorkspaceResponse` | `workspaces`, `activity_events` |
| `GET` | `/api/tasks` | List workspace tasks | None | `?project_id&status&priority&assignee_id&due_before&overdue&search` | `List[TaskResponse]` | `tasks`, `projects`, `clients`, `milestones`, `users` |
| `POST` | `/api/tasks` | Create workspace task (`project_id` required) | None | `TaskCreate` | `201 TaskResponse` | `tasks`, `activity_events` |
| `PATCH` | `/api/tasks/{task_id}` | Update task | None | `TaskUpdate` | `TaskResponse` | `tasks`, `activity_events` |
| `DELETE` | `/api/tasks/{task_id}` | Delete task | None | — | `MessageResponse` | `tasks`, `activity_events` |
| `GET` | `/api/projects/{project_id}/milestones` | List project milestones | None | — | `List[MilestoneResponse]` | `milestones`, `tasks` |
| `POST` | `/api/projects/{project_id}/milestones` | Create milestone | None | `MilestoneCreate` | `201 MilestoneResponse` | `milestones`, `activity_events` |
| `PATCH` | `/api/projects/{project_id}/milestones/{milestone_id}` | Update milestone | None | `MilestoneUpdate` | `MilestoneResponse` | `milestones`, `activity_events` |
| `DELETE` | `/api/projects/{project_id}/milestones/{milestone_id}` | Delete milestone | None | — | `MessageResponse` | `milestones`, `activity_events` |
| `GET` | `/api/projects/{project_id}/tasks` | List project tasks | None | `?status&priority&overdue` | `List[TaskResponse]` | `tasks` |
| `POST` | `/api/projects/{project_id}/tasks` | Create project task | None | `TaskCreate` | `201 TaskResponse` | `tasks`, `activity_events` |
| `PATCH` | `/api/projects/{project_id}/tasks/{task_id}` | Update project task | None | `TaskUpdate` | `TaskResponse` | `tasks`, `activity_events` |
| `DELETE` | `/api/projects/{project_id}/tasks/{task_id}` | Delete project task | None | — | `MessageResponse` | `tasks`, `activity_events` |
| `GET` | `/api/projects/{project_id}/feedback` | List client feedback | None | — | `List[ClientFeedbackResponse]` | `client_feedback` |
| `POST` | `/api/projects/{project_id}/feedback` | Create feedback item | None | `ClientFeedbackCreate` | `201 ClientFeedbackResponse` | `client_feedback`, `activity_events` |
| `PATCH` | `/api/projects/{project_id}/feedback/{feedback_id}` | Update feedback | None | `ClientFeedbackUpdate` | `ClientFeedbackResponse` | `client_feedback`, `activity_events` |
| `DELETE` | `/api/projects/{project_id}/feedback/{feedback_id}` | Delete feedback | None | — | `MessageResponse` | `client_feedback`, `activity_events` |
| `GET` | `/api/projects/{project_id}/commitments` | List decisions & commitments | None | — | `List[CommitmentResponse]` | `commitments` |
| `POST` | `/api/projects/{project_id}/commitments` | Create decision/commitment | None | `CommitmentCreate` | `201 CommitmentResponse` | `commitments`, `activity_events` |
| `PATCH` | `/api/projects/{project_id}/commitments/{commitment_id}` | Update decision/commitment | None | `CommitmentUpdate` | `CommitmentResponse` | `commitments`, `activity_events` |
| `DELETE` | `/api/projects/{project_id}/commitments/{commitment_id}` | Delete decision/commitment | None | — | `MessageResponse` | `commitments`, `activity_events` |
| `GET` | `/api/projects/{project_id}/links` | List project links | None | — | `List[ProjectLinkResponse]` | `project_links` |
| `POST` | `/api/projects/{project_id}/links` | Create project link | None | `ProjectLinkCreate` | `201 ProjectLinkResponse` | `project_links`, `activity_events` |
| `PATCH` | `/api/projects/{project_id}/links/{link_id}` | Update project link | None | `ProjectLinkUpdate` | `ProjectLinkResponse` | `project_links`, `activity_events` |
| `DELETE` | `/api/links/{link_id}` | Delete link | None | — | `MessageResponse` | `project_links`, `activity_events` |
| `GET` | `/api/projects/{project_id}/activity` | List project activity events | None | `?limit=100` (`1–500`) | `List[ActivityEventResponse]` | `activity_events` |

### 8.5 Meetings (6 endpoints — `meetings.py`)

| Method | Endpoint | Purpose | Auth | Request / Query | Response | DB Ops | Dependencies |
|---|---|---|---|---|---|---|---|
| `GET` | `/api/meetings` | List meetings | None | `?project_id&client_id&status` | `List[MeetingResponse]` | Read `meetings`, `clients`, `projects` | `meeting_service` |
| `POST` | `/api/meetings` | Schedule meeting (+ optional Calendar Meet event) | None | `MeetingCreate` | `201 MeetingResponse` | Insert `meetings`, `activity_events` | `meeting_service`, `google_meet_service` |
| `GET` | `/api/meetings/{meeting_id}` | Get meeting detail | None | — | `MeetingResponse` | Read `meetings` | `meeting_service` |
| `POST` | `/api/meetings/{meeting_id}/refresh-link` | Poll Google Calendar for pending Meet link | None | — | `MeetingResponse` | Update `meetings` | `google_meet_service` |
| `PATCH` | `/api/meetings/{meeting_id}` | Update meeting | None | `MeetingUpdate` | `MeetingResponse` | Update `meetings`, insert `activity_events` | `meeting_service` |
| `DELETE` | `/api/meetings/{meeting_id}` | Delete meeting | None | — | `MessageResponse` | Delete `meetings`, insert `activity_events` | `meeting_service` |

### 8.6 Transcription, Whisper Model & Chrome Extension (17 endpoints — `live.py`)

| Method | Endpoint | Purpose | Auth | Request / Query | Response | DB / FS Ops | Dependencies |
|---|---|---|---|---|---|---|---|
| `GET` | `/api/transcription/config` | Non-secret STT & Gemini readiness | None | — | `TranscriptionConfigResponse` | None | `whisper_service`, `whisper_bootstrap` |
| `GET` | `/api/transcription/model/status` | Package, disk, device & model cache status | None | — | JSON dict | Checks disk & `models/whisper/` | `whisper_bootstrap` |
| `POST` | `/api/transcription/model/prepare` | Start background model download/verify | None | — | Status dict | Writes `.model_status.json` & model files | `whisper_bootstrap`, Hugging Face Hub |
| `POST` | `/api/extension/pairing-code` | Generate 6-char pairing code (10m TTL) | None | — | `PairingCodeResponse` | Insert `extension_pairing_codes` | `live_transcription` |
| `POST` | `/api/extension/pair` | Exchange code for `br_ext_*` token | None | `PairExtensionRequest` | `PairExtensionResponse` | Update code `used_at`, insert `extension_tokens` | `live_transcription` |
| `GET` | `/api/extension/whoami` | Verify token & return workspace/readiness | **Bearer** | `Authorization` header | `ExtensionWhoamiResponse` | Read `extension_tokens`, `workspaces`, `users` | `live_transcription` |
| `GET` | `/api/extension/devices` | List paired/revoked devices (hashes hidden) | None | — | `List[ExtensionDeviceSummary]` | Read `extension_tokens` | `live_transcription` |
| `DELETE` | `/api/extension/devices/{device_id}` | Revoke extension token | None | — | `MessageResponse` | Set `revoked_at` | `live_transcription` |
| `GET` | `/api/extension/meetings` | List workspace meetings for extension | **Bearer** | `Authorization` header | `List[MeetingResponse]` | Read `meetings` (limit 40) | `meeting_service` |
| `POST` | `/api/extension/meetings/{meeting_id}/upload-recording` | Upload stereo WAV & queue transcription | **Bearer** | Multipart `file`, `client_upload_id`, `duration_seconds`, `run_gemini` | `RecordingUploadResponse` | Save WAV + `job.json`, update `meetings`, start thread | `whisper_service` |
| `GET` | `/api/extension/meetings/{meeting_id}/status` | Poll Faster-Whisper job status | **Bearer** | `Authorization` header | `TranscriptionJobStatusResponse` | Read `job.json`, count `transcript_chunks` | `whisper_service` |
| `POST` | `/api/extension/meetings/{meeting_id}/transcription/retry` | Retry failed transcription | **Bearer** | `?run_gemini=true` | `TranscriptionJobStatusResponse` | Re-queue daemon thread | `whisper_service` |
| `POST` | `/api/meetings/{meeting_id}/upload-recording` | Web UI direct audio upload | None | Multipart `file`, `client_upload_id`, `duration_seconds`, `run_gemini` | `RecordingUploadResponse` | Same as extension upload | `whisper_service` |
| `GET` | `/api/meetings/{meeting_id}/transcription/status` | Web UI poll transcription job status | None | — | `TranscriptionJobStatusResponse` | Read `job.json`, count `transcript_chunks` | `whisper_service` |
| `POST` | `/api/meetings/{meeting_id}/transcription/retry` | Web UI retry failed transcription | None | `?run_gemini=true` | `TranscriptionJobStatusResponse` | Re-queue daemon thread | `whisper_service` |
| `GET` | `/api/meetings/{meeting_id}/transcript` | Fetch chunks + job state + meeting metadata | None | — | `MeetingTranscriptStateResponse` | Read `meetings`, `transcript_chunks`, `job.json` | `live_transcription`, `whisper_service` |
| `POST` | `/api/meetings/{meeting_id}/transcription/stop` | Finalize saved chunks into `Source` (+ optional Gemini) | None | `?run_gemini=true` | `MeetingTranscriptStateResponse` | Upsert `sources`, update `meetings`, log activity | `live_transcription`, `transcript_service` |

### 8.7 Review, Checklists, Questions & Briefs (14 endpoints — `review.py`)

Prefix: `/api/projects/{project_id}`

| Method | Endpoint | Purpose | Auth | Request | Response | DB Ops |
|---|---|---|---|---|---|---|
| `PATCH` | `/requirements/{requirement_id}` | Edit requirement fields/status | None | `RequirementUpdateRequest` | `RequirementResponse` | Update `requirements`, insert `requirement_history`, `activity_events` |
| `POST` | `/requirements/{requirement_id}/resolve-conflict` | Resolve flagged conflict | None | `ConflictResolutionRequest` | `RequirementResponse` | Update `requirements`, insert `requirement_history`, `activity_events` |
| `POST` | `/requirements/{requirement_id}/approve` | Approve/reject requirement | None | `RequirementApprovalRequest` | `RequirementResponse` | Update `requirements`, insert `approvals`, `requirement_history`, `activity_events` |
| `GET` | `/checklist` | Compute checklist coverage | None | — | `ProjectChecklistResponse` | Read `projects`, `requirements` |
| `PUT` | `/checklist` | Save customized checklist config | None | `ProjectChecklistUpdateRequest` | `ProjectChecklistResponse` | Update `projects.checklist_json` |
| `GET` | `/questions` | List client questions | None | — | `List[ClientQuestionResponse]` | Read `client_questions` |
| `POST` | `/questions/generate` | Auto-generate open questions from gaps | None | — | `List[ClientQuestionResponse]` | Insert `client_questions` |
| `POST` | `/questions` | Create custom question | None | `ClientQuestionCreateRequest` | `201 ClientQuestionResponse` | Insert `client_questions` |
| `PATCH` | `/questions/{question_id}` | Update/answer question | None | `ClientQuestionUpdateRequest` | `ClientQuestionResponse` | Update `client_questions` |
| `DELETE` | `/questions/{question_id}` | Delete question | None | — | `MessageResponse` | Delete `client_questions` |
| `GET` | `/brief` | Get synthesized project brief | None | — | `ProjectBriefResponse` | Read/auto-create `project_briefs`, load reqs/questions/approvals/evidence |
| `PATCH` | `/brief` | Edit brief text fields | None | `ProjectBriefUpdateRequest` | `ProjectBriefResponse` | Update `project_briefs`, insert `activity_events` |
| `POST` | `/brief/approve` | Approve/set status of brief | None | `ProjectBriefApprovalRequest` | `ProjectBriefResponse` | Update `project_briefs`, `projects.status`, insert `approvals`, `activity_events` |
| `GET` | `/brief/pdf` | Download brief as PDF | None | — | `application/pdf` attachment | Read brief data; `fpdf2` renders PDF bytes |

### 8.8 Google Meet & Calendar Integration (7 endpoints — `google_meet.py`)

Prefix: `/api/integrations/google-meet`

| Method | Endpoint | Purpose | Auth | Request | Response | DB / External |
|---|---|---|---|---|---|---|
| `GET` | `/status` | Config, connection & scope status | None | — | `GoogleMeetStatusResponse` | Read `google_oauth_tokens` |
| `GET` | `/auth-url` | Generate OAuth consent URL + CSRF state | None | — | `GoogleAuthUrlResponse` | In-memory `_PENDING_STATES` |
| `GET` | `/callback` | Handle Google redirect & exchange code | CSRF `state` | `?code&state&error` | `302 RedirectResponse` to frontend | Exchange token, fetch userinfo, upsert `google_oauth_tokens` |
| `POST` | `/disconnect` | Revoke token & delete local row | None | — | `MessageResponse` | `POST oauth2.googleapis.com/revoke`, delete `google_oauth_tokens` |
| `GET` | `/meetings` | List completed Meet `conferenceRecords` | None | — | `GoogleMeetListResponse` | Refresh token if needed; Meet REST v2 API |
| `GET` | `/calendar-events` | List Calendar events with Meet links (-60d to +30d) | None | — | `GoogleCalendarMeetListResponse` | Calendar API v3 |
| `POST` | `/import` | Import Meet transcript into `sources` + Gemini | None | `GoogleMeetImportRequest` | `GoogleMeetImportResponse` (`409` dup) | Meet v2 entries + participants API; save `sources`; `ai_extraction` |

### 8.9 Manual Transcript Import & Approval Queue (7 endpoints — `transcripts.py`)

Prefix: `/api/transcripts`

| Method | Endpoint | Purpose | Auth | Request | Response | DB Ops |
|---|---|---|---|---|---|---|
| `GET` | `/api/transcripts` | List imported/Meet transcripts & suggestion counts | None | `?project_id&client_id` | `List[ImportedTranscriptSummary]` | Read `sources`, `projects`, `clients`, count `transcript_suggestions` |
| `POST` | `/api/transcripts/import` | Upload `.txt`, `.docx`, or `.vtt` transcript (<=5 MB) | None | Multipart `file`, `project_id`, metadata, `analyze` | `201 ImportedTranscriptDetail` (`409` dup) | Insert `sources`, `activity_events`, optional Gemini suggestions |
| `POST` | `/api/transcripts/import-text` | Import pasted transcript text | None | `TranscriptTextImportRequest` | `201 ImportedTranscriptDetail` (`409` dup) | Insert `sources`, `activity_events`, optional Gemini suggestions |
| `GET` | `/api/transcripts/{source_id}` | Full transcript text & suggestions | None | — | `ImportedTranscriptDetail` | Read `sources`, `transcript_suggestions` |
| `POST` | `/api/transcripts/{source_id}/extract` | Re-run Gemini extraction (preserves decided rows) | None | — | `AnalysisResultSummary` | Replace `pending` `transcript_suggestions`, insert `activity_events` |
| `POST` | `/api/transcripts/suggestions/{suggestion_id}/approve` | Approve suggestion → create official project entity | None | — | `SuggestionActionResponse` | Insert `Requirement`/`Task`/`Commitment`/`ClientQuestion`, update suggestion |
| `POST` | `/api/transcripts/suggestions/{suggestion_id}/dismiss` | Dismiss suggestion without mutating project | None | — | `SuggestionActionResponse` | Update suggestion `approval_status='dismissed'`, insert `activity_events` |

---

## 9. Database Design and Data Models

### 9.1 Database Engine, Migrations & Current State

- **Engine:** SQLite (`backend/briefready.db`), `check_same_thread=False`, `PRAGMA foreign_keys=ON` enabled on every connection in [`backend/app/db/session.py`](file:///d:/Brief-ready/backend/app/db/session.py#L20-L25).
- **Initialization:** On startup, [`main.py`](file:///d:/Brief-ready/backend/app/main.py#L14) calls `init_db()` (`Base.metadata.create_all()` + `_ensure_sqlite_columns()` lightweight `ALTER TABLE` helper) rather than running Alembic automatically.
- **Alembic History (current head: `0004_live_transcription`):**
  1. `0001_priority1_pm_foundation` — Workspace, user, client, and PM tables (`milestones`, `tasks`, `client_feedback`, `commitments`, `project_links`, `activity_events`).
  2. `0002_transcript_import` — Transcript metadata columns on `sources` + `transcript_suggestions`.
  3. `0003_meetings` — `meetings` table for Google Calendar Meet scheduling.
  4. `0004_live_transcription` — `transcript_chunks`, `extension_pairing_codes`, `extension_tokens`.
- **Total Tables:** **25** (24 SQLAlchemy ORM models in [`backend/app/models/__init__.py`](file:///d:/Brief-ready/backend/app/models/__init__.py) + `alembic_version`).

### 9.2 Entity-Relationship Diagram (All 24 ORM Models)

```mermaid
erDiagram
    workspaces ||--o{ workspace_members : has
    users ||--o{ workspace_members : joins
    workspaces ||--o{ clients : owns
    workspaces ||--o{ projects : owns
    workspaces ||--o{ meetings : owns
    workspaces ||--o{ tasks : owns
    workspaces ||--o{ milestones : owns
    workspaces ||--o{ client_feedback : owns
    workspaces ||--o{ commitments : owns
    workspaces ||--o{ project_links : owns
    workspaces ||--o{ activity_events : logs
    workspaces ||--o{ transcript_chunks : scopes
    workspaces ||--o{ transcript_suggestions : scopes
    workspaces ||--o{ extension_pairing_codes : issues
    workspaces ||--o{ extension_tokens : grants
    workspaces ||--o{ google_oauth_tokens : connects

    users ||--o{ projects : owns_optional
    users ||--o{ tasks : assigned_to
    users ||--o{ extension_pairing_codes : creates
    users ||--o{ extension_tokens : owns

    clients ||--o{ projects : has
    clients ||--o{ meetings : attends
    clients ||--o{ sources : linked_optional
    clients ||--o{ project_links : attaches
    clients ||--o{ activity_events : subject_of

    projects ||--o{ sources : contains
    projects ||--o{ requirements : defines
    projects ||--o{ approvals : records
    projects ||--o{ client_questions : tracks
    projects ||--o| project_briefs : summarizes
    projects ||--o{ milestones : schedules
    projects ||--o{ tasks : tracks
    projects ||--o{ client_feedback : receives
    projects ||--o{ commitments : records
    projects ||--o{ project_links : references
    projects ||--o{ activity_events : logs
    projects ||--o{ meetings : links
    projects ||--o{ transcript_suggestions : queues

    sources ||--o{ evidence_references : backs
    sources ||--o{ transcript_suggestions : generates
    sources ||--o{ requirements : originated_from
    sources ||--o{ meetings : transcript_of
    sources ||--o{ tasks : referenced_by
    sources ||--o{ client_feedback : referenced_by
    sources ||--o{ commitments : referenced_by

    requirements ||--o{ evidence_references : supported_by
    requirements ||--o{ requirement_history : audited_by
    requirements ||--o{ approvals : approved_by
    requirements ||--o{ client_questions : clarifies
    requirements ||--o{ commitments : linked_to

    meetings ||--o{ transcript_chunks : contains
    milestones ||--o{ tasks : groups
```

### 9.3 Complete Table Inventory (Verified Live SQLite Schema)

> **Schema Integrity Note:** On the live SQLite file, `projects`, `google_oauth_tokens`, and `sources.client_id` predate strict FK recreation (0 enforced SQLite FK constraints on `projects` and `google_oauth_tokens`, only `project_id` enforced on `sources`), even though the SQLAlchemy ORM models declare those foreign keys.

| Table (ORM File) | Cols | Key Columns & Types | Enforced Live FKs & Cascades | Unique / Notable Indexes | Seeded Rows |
|---|---:|---|---|---|---:|
| `users` (`workspace.py`) | 8 | `id` PK, `email` VARCHAR(255) NN, `full_name` VARCHAR(150) NN, `password_hash` VARCHAR(255), `is_active` BOOL, `is_local_default` BOOL, timestamps | — | Unique `email` | 1 |
| `workspaces` (`workspace.py`) | 6 | `id` PK, `name` VARCHAR(200) NN, `slug` VARCHAR(120) NN, `workspace_type` VARCHAR(30) NN (`'individual'`), timestamps | — | Unique `slug` | 1 |
| `workspace_members` (`workspace.py`) | 5 | `id` PK, `workspace_id` INT NN, `user_id` INT NN, `role` VARCHAR(30) NN (`'owner'`), `created_at` | `workspace_id` CASCADE, `user_id` CASCADE | Unique `(workspace_id, user_id)` | 1 |
| `clients` (`client.py`) | 12 | `id` PK, `workspace_id` INT NN, `name` VARCHAR(200) NN, `company_name`, `email`, `phone`, `website`, `company_info`, `contact_info`, `notes`, timestamps | `workspace_id` CASCADE | `workspace_id`, `name` | 3 |
| `projects` (`project.py`) | 17 | `id` PK, `name` VARCHAR(200) NN, `project_type` VARCHAR(100) NN, `description`, `checklist_json`, `status` VARCHAR(50) NN, `priority` VARCHAR(30) (`'medium'`), `start_date`, `target_end_date`, `budget` NUMERIC(12,2), `currency` (`'USD'`), `archived_at`, `workspace_id`, `client_id`, `owner_id`, timestamps | *ORM defines CASCADE/SET NULL; 0 live SQLite FKs* | `workspace_id`, `client_id`, `owner_id`, `status`, `priority`, `target_end_date`, `name`, `project_type` | 5 |
| `sources` (`source.py`) | 17 | `id` PK, `project_id` INT NN, `client_id`, `title` VARCHAR(200) NN, `source_type` VARCHAR(50) NN, `participants`, `raw_content` TEXT NN, `original_content`, `external_ref`, `meeting_title`, `meeting_date`, `meeting_ref`, `file_name`, `file_format`, `content_hash` VARCHAR(64), `speakers_json`, `created_at` | `project_id` CASCADE (*ORM also declares `client_id` SET NULL*) | Unique `(project_id, external_ref)`; `content_hash`, `client_id` | 3 |
| `meetings` (`meeting.py`) | 25 | `id` PK, `workspace_id`, `client_id`, `project_id`, `source_id`, `title`, `description`, `start_time`, `end_time`, `timezone`, `attendees_json`, `calendar_event_id`, `calendar_html_link`, `meet_link`, `meeting_code`, `conference_status`, `status`, `transcription_status`, `duration_seconds`, `stt_provider`, `estimated_cost_usd`, `started_at`, `ended_at`, timestamps | `workspace_id` CASCADE, `project_id` CASCADE, `client_id` SET NULL, `source_id` SET NULL | Unique `calendar_event_id`; `start_time`, `status`, FKs | 4 |
| `transcript_chunks` (`live.py`) | 13 | `id` PK, `workspace_id`, `meeting_id`, `seq` INT NN, `channel` INT NN, `speaker` VARCHAR(120) NN, `text` TEXT NN, `start_ms`, `end_ms`, `is_final` BOOL, `confidence` FLOAT, `provider` VARCHAR(40) default `'deepgram'` *(legacy default)*, `created_at` | `workspace_id` CASCADE, `meeting_id` CASCADE | Unique `(meeting_id, seq)` | 16 |
| `extension_pairing_codes` (`live.py`) | 7 | `id` PK, `workspace_id`, `user_id`, `code` VARCHAR(16) NN, `expires_at`, `used_at`, `created_at` | `workspace_id` CASCADE, `user_id` CASCADE | Unique `code` | 5 |
| `extension_tokens` (`live.py`) | 8 | `id` PK, `workspace_id`, `user_id`, `label` VARCHAR(120), `token_hash` VARCHAR(64) NN, `last_used_at`, `revoked_at`, `created_at` | `workspace_id` CASCADE, `user_id` CASCADE | Unique `token_hash` | 3 |
| `transcript_suggestions` (`transcript_suggestion.py`) | 23 | `id` PK, `workspace_id`, `project_id`, `source_id`, `suggestion_type` VARCHAR(40), `title`, `description`, `priority`, `owner_party`, `due_date_text`, `exact_quotation`, `speaker`, `timestamp_label`, `start_offset`, `end_offset`, `is_verified` BOOL, `confidence_score`, `rationale`, `approval_status` (`'pending'`), `applied_entity_type`, `applied_entity_id`, `reviewed_at`, `created_at` | `workspace_id` CASCADE, `project_id` CASCADE, `source_id` CASCADE | `approval_status`, `suggestion_type`, FKs | 6 |
| `requirements` (`requirement.py`) | 22 | `id` PK, `project_id`, `source_id`, `code` VARCHAR(40), `title`, `description`, `category`, `priority`, `status`, `confidence_score`, `explanation`, `actor_type`, `polarity`, `checklist_field`, `previous_statement`, `conflict_resolution_note`, `conflict_resolved` BOOL, `approval_status`, `is_missing_info` BOOL, `has_conflict` BOOL, timestamps | `project_id` CASCADE, `source_id` SET NULL | `project_id`, `source_id`, `status` | 5 |
| `requirement_history` (`requirement_history.py`) | 10 | `id` PK, `requirement_id`, `change_type`, `previous_status`, `new_status`, `previous_description`, `new_description`, `note`, `changed_by`, `created_at` | `requirement_id` CASCADE | `requirement_id` | 0 |
| `evidence_references` (`evidence.py`) | 10 | `id` PK, `requirement_id`, `source_id`, `excerpt` TEXT NN, `speaker`, `timestamp_label`, `start_offset`, `end_offset`, `is_verified` BOOL, `created_at` | `requirement_id` CASCADE, `source_id` CASCADE | `requirement_id`, `source_id` | 4 |
| `approvals` (`approval.py`) | 7 | `id` PK, `project_id`, `requirement_id`, `reviewer_name`, `decision`, `comment`, `created_at` | `project_id` CASCADE, `requirement_id` CASCADE | `project_id`, `requirement_id` | 0 |
| `google_oauth_tokens` (`oauth_token.py`) | 12 | `id` PK, `workspace_id`, `provider` VARCHAR(50), `account_email`, `account_name`, `access_token` TEXT NN, `refresh_token` TEXT, `token_type`, `scope`, `expires_at`, timestamps | *ORM defines `workspace_id` CASCADE; 0 live SQLite FKs* | Unique `(workspace_id, provider)` | 1 |
| `client_questions` (`question.py`) | 10 | `id` PK, `project_id`, `requirement_id`, `checklist_field`, `question_text` TEXT NN, `rationale`, `answer_text`, `status`, timestamps | `project_id` CASCADE, `requirement_id` CASCADE | `project_id`, `requirement_id` | 2 |
| `project_briefs` (`brief.py`) | 11 | `id` PK, `project_id` NN, `project_overview`, `client_objectives`, `delivery_timeline`, `additional_notes`, `approval_status`, `approved_by`, `approved_at`, timestamps | `project_id` CASCADE | Unique `project_id` | 3 |
| `milestones` (`project_management.py`) | 11 | `id` PK, `workspace_id`, `project_id`, `title`, `description`, `due_date`, `status` (`'not_started'`), `position`, `completed_at`, timestamps | `workspace_id` CASCADE, `project_id` CASCADE | `status`, `due_date`, FKs | 4 |
| `tasks` (`project_management.py`) | 16 | `id` PK, `workspace_id`, `project_id`, `milestone_id`, `assignee_id`, `source_id`, `title`, `description`, `status`, `priority`, `due_date`, `completed_at`, `notes`, `position`, timestamps | `workspace_id` CASCADE, `project_id` CASCADE, `milestone_id` SET NULL, `assignee_id` SET NULL, `source_id` SET NULL | `status`, `priority`, `due_date`, FKs | 7 |
| `client_feedback` (`project_management.py`) | 13 | `id` PK, `workspace_id`, `project_id`, `deliverable`, `description`, `date_received`, `status`, `response_notes`, `action_required` BOOL, `approval_status`, `source_id`, timestamps | `workspace_id` CASCADE, `project_id` CASCADE, `source_id` SET NULL | `status`, `date_received`, FKs | 3 |
| `commitments` (`project_management.py`) | 13 | `id` PK, `workspace_id`, `project_id`, `kind` (`'commitment'`), `party` (`'freelancer'`), `title`, `description`, `due_date`, `status` (`'open'`), `source_id`, `requirement_id`, timestamps | `workspace_id` CASCADE, `project_id` CASCADE, `source_id` SET NULL, `requirement_id` SET NULL | `kind`, `status`, `due_date`, FKs | 3 |
| `project_links` (`project_management.py`) | 9 | `id` PK, `workspace_id`, `project_id`, `client_id`, `title`, `url` VARCHAR(1000), `link_type` (`'document'`), `description`, `created_at` | `workspace_id` CASCADE, `project_id` CASCADE, `client_id` CASCADE | FKs | 2 |
| `activity_events` (`project_management.py`) | 11 | `id` PK, `workspace_id`, `project_id`, `client_id`, `entity_type`, `entity_id`, `action`, `summary`, `details_json`, `actor_name`, `created_at` | `workspace_id` CASCADE, `project_id` CASCADE, `client_id` SET NULL | `created_at`, `entity_type`, FKs | 3 |
| `alembic_version` (Alembic metadata) | 1 | `version_num` VARCHAR(32) PK | — | PK | 1 |

---

## 10. Google Integration and OAuth

Implementation: [`backend/app/services/google_meet_service.py`](file:///d:/Brief-ready/backend/app/services/google_meet_service.py) and [`backend/app/api/routes/google_meet.py`](file:///d:/Brief-ready/backend/app/api/routes/google_meet.py).

### 10.1 Required Environment Variables (Names Only)

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REDIRECT_URI` (defaults to `http://127.0.0.1:8000/api/integrations/google-meet/callback`)

### 10.2 OAuth 2.0 Scopes Requested

1. `https://www.googleapis.com/auth/calendar.events` — Create/read primary calendar events and auto-generate Meet links. (`calendar` full scope is also accepted by `has_calendar_write_scope()`.)
2. `https://www.googleapis.com/auth/meetings.space.readonly` — List completed Google Meet `conferenceRecords` and read Meet transcripts/participants.
3. `https://www.googleapis.com/auth/userinfo.email` — Identify connected account email.
4. `https://www.googleapis.com/auth/userinfo.profile` — Identify connected account display name.

### 10.3 Authorization, CSRF & Token Lifecycle

- **Auth URL:** Uses `access_type=offline`, `prompt=consent`, `include_granted_scopes=true`, and a 24-byte `secrets.token_urlsafe` `state` stored in memory (`_PENDING_STATES`, 10-minute expiry).
- **Callback Handling:** Validates and consumes `state` (one-time use), exchanges `code` via `POST https://oauth2.googleapis.com/token`, fetches user profile via `userinfo`, stores tokens server-side in `google_oauth_tokens`, and redirects the browser to `{FRONTEND_URL}/integrations/google-meet?connected=1` (or `?oauth_error=...`).
- **Auto-Refresh (`_ensure_valid_access_token`):** Refreshes access tokens automatically whenever `expires_at <= now + 60s` using `grant_type=refresh_token`.
- **Disconnect:** Attempts remote revocation at `https://oauth2.googleapis.com/revoke` (ignores remote errors) and deletes local token rows for the workspace.

### 10.4 Google Calendar vs. Google Meet API Distinction

| Capability | API Used | What Actually Works |
|---|---|---|
| **Create meeting with Meet link** | Google Calendar API v3 (`POST /calendars/primary/events?conferenceDataVersion=1&sendUpdates=none`) | Creates calendar event with `hangoutsMeet` conference request; polls `GET /events/{event_id}` up to 5× with bounded backoff (`min(0.5*attempt, 2.5)s`) until Meet link propagates. |
| **Refresh pending Meet link** | Google Calendar API v3 (`GET /events/{event_id}`) | Picks up asynchronously created Meet link later. |
| **List Calendar Meet events** | Google Calendar API v3 (`GET /calendars/primary/events`) | Lists events within `-60 days` to `+30 days` (`maxResults=50`) that contain `hangoutLink` or `meet.google.com` entry points. |
| **List completed Meet sessions** | Google Meet API v2 (`GET /conferenceRecords?pageSize=25`) | Returns **only completed** sessions (`endTime != None`) and checks `/transcripts` availability (`FILE_GENERATED` / `ENDED`). |
| **Import Meet transcript** | Google Meet API v2 (`GET /{transcript_name}/entries` paginated + `GET /{participant}` cached) | Formats `[HH:MM:SS UTC] Speaker: text`, deduplicates on `external_ref = conference_record_name`, saves to `sources`, and runs `ai_extraction.analyze_source()`. |

### 10.5 Limitations

- Google Meet v2 **transcripts only exist** when Google Meet's native transcription feature was enabled on a qualifying Google Workspace plan. Personal Gmail accounts typically cannot generate Meet API transcripts — which is why BriefReady provides the Chrome extension + local Faster-Whisper pipeline.
- `_PENDING_STATES` is stored in memory; restarting the backend mid-OAuth invalidates the handshake.
- Only one Google connection per `(workspace_id, provider='google_meet')`.

---

## 11. Security and Data Privacy

### 11.1 Audit Summary

| Area | Current Implementation | Assessment & Gaps |
|---|---|---|
| **Password Handling** | `users.password_hash` exists, always `None` for the local default user. No login flow. | Safe for localhost-only dev; **do not expose publicly** without adding auth. |
| **Extension Authentication** | 6-char one-time pairing codes (10m TTL); Bearer tokens generated via `secrets.token_urlsafe(32)` and stored **only as SHA-256 hashes** (`token_hash`); revocable via `revoked_at`. | Strong pattern for local device pairing. |
| **Google OAuth Token Storage** | Stored server-side in SQLite (`google_oauth_tokens.access_token`, `refresh_token`) **in plaintext** (not encrypted at rest). | Acceptable only on a trusted local disk; production should encrypt tokens at rest (e.g., KMS/Fernet). |
| **Environment Variables & Secrets** | Loaded via `python-dotenv` from `backend/.env` (gitignored). `.env.example` contains variable names only. Never returned in API responses. | Good hygiene; verify before commits. |
| **CORS Configuration** | Controlled by `CORS_ORIGINS` (default `http://localhost:5173,http://127.0.0.1:5173`), `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`. | Restrictive default origins; narrow methods/headers in production. |
| **File Upload Security** | Audio: extension allow-list + 500 MB cap + filename sanitized via `recording_{upload_id[:16]}{ext}`. Transcripts: allow-list (`.txt`, `.docx`, `.vtt`) + 5 MB cap + `Path(file_name).name`. | Good baseline; add MIME/magic-byte inspection and DOCX zip-bomb size limits (`word/document.xml` decompression limit). |
| **SQL Injection** | Parameterized SQLAlchemy 2.0 ORM queries throughout. Only static SQL is `SELECT 1` in health check and internal DDL column names in `_ensure_sqlite_columns()`. | Low risk. |
| **Audio & Transcript Privacy** | Audio files stay strictly on local disk (`backend/recordings/`, gitignored) and Chrome IndexedDB until upload succeeds. Whisper runs locally. **Only text transcripts** leave the device when `GEMINI_API_KEY` is configured. | Clear, honest boundary documented in `/privacy` and `PRIVACY_POLICY.md`. |
| **Recording Consent** | Extension enforces a mandatory consent checkbox before enabling **Start Recording**, provides a copyable verbal notice, and displays a persistent red `REC` toolbar badge. | Strong privacy-by-design compliance. |
| **Web UI Access Control** | Zero auth on non-`/api/extension/*` endpoints. | **Critical limitation** if deployed beyond `127.0.0.1`. |
| **Chrome Extension Audit** | No remotely hosted executable code, no obfuscation, no embedded API keys or OAuth secrets, minimal MV3 permissions (`tabCapture`, `offscreen`, `activeTab`, `storage`, `tabs`). | Ready for future CWS review (not yet submitted/published). |

---

## 12. Project Directory Structure

Generated excluding `node_modules/`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `dist/`, `.git/`, model weights, recordings, and `.bak` files.

```text
d:\Brief-ready\
├── .env.example                        # Root template listing all env var names (no secrets)
├── .gitignore                          # Excludes .env, *.db, *.bak, models/, recordings/, .venv/, node_modules/
├── BRIEFREADY_COMPLETE_DOCUMENTATION.md # This document
├── README.md                           # Quickstart & 4-developer Windows setup guide
├── package.json                        # Convenience scripts (frontend:dev/build, backend:dev/test)
├── setup.bat / setup.ps1               # One-command Windows setup (venv, pip, npm, seed, Whisper model)
├── start-dev.bat / start-dev.ps1       # Launches FastAPI (:8000) & Vite (:5173) together
├── docs/
│   └── WEB_STORE_READINESS.md          # Chrome Web Store readiness checklist (unpublished status)
├── scripts/
│   ├── build_extension_zip.py          # Allow-listed ZIP packager + SHA-256 metadata writer
│   ├── seed_sample_data.py             # CLI wrapper for safe --if-empty starter DB seeding
│   └── setup_whisper.py                # CLI wrapper for Whisper disk check, download & load verify
├── backend/
│   ├── .env.example                    # Backend env template (no secrets)
│   ├── alembic.ini                     # Alembic configuration
│   ├── pytest.ini                      # Pytest config (pythonpath = ., testpaths = tests)
│   ├── requirements.txt                # Pinned Python dependencies (incl. faster-whisper==1.2.1, ctranslate2==4.9.4)
│   ├── alembic/
│   │   ├── env.py, script.py.mako
│   │   └── versions/                   # 0001..0004 migrations
│   ├── app/
│   │   ├── main.py                     # FastAPI app factory, CORS, lifespan init_db + seed_if_empty
│   │   ├── core/config.py              # Settings dataclass reading backend/.env
│   │   ├── db/{base.py, session.py}    # SQLAlchemy engine, PRAGMA foreign_keys, init_db
│   │   ├── api/
│   │   │   ├── router.py               # Mounts 10 routers under /api
│   │   │   └── routes/                 # clients, dashboard, google_meet, health, live, meetings, pm, projects, review, transcripts
│   │   ├── models/                     # 15 files defining 24 ORM tables
│   │   ├── schemas/                    # 13 Pydantic v2 schema modules
│   │   └── services/                   # ai_extraction, google_meet_service, live_transcription, meeting_service,
│   │                                   # pm_service, project_service, review_service, sample_seed, stt_provider (legacy),
│   │                                   # transcript_parser, transcript_service, whisper_bootstrap, whisper_service, workspace_service
│   └── tests/                          # 9 pytest files (39 test functions; note test_phase_c_live.py stale)
├── chrome-extension/                   # Manifest V3 recorder (v1.0.0)
│   ├── manifest.json                   # Audited minimal permissions
│   ├── background.js                   # MV3 service worker (state machine, pairing, upload, polling)
│   ├── offscreen.html / offscreen.js   # Dual-channel capture, speaker pass-through, IndexedDB buffer, WAV assembler
│   ├── dual-channel-worklet.js         # AudioWorklet downsampler (16 kHz stereo PCM16 + RMS metrics)
│   ├── popup.html / popup.css / popup.js # 11-state matte light UI matching BriefReady web app
│   ├── permission.html / permission.js # Dedicated mic permission & device selector (options_ui)
│   ├── icons/                          # icon16.png, icon32.png, icon48.png, icon128.png
│   ├── README.md
│   └── store-assets/                   # Listing, Privacy Policy, Data Disclosure, Permission Justifications, screenshots
└── frontend/
    ├── .env.example                    # VITE_API_BASE_URL=/api
    ├── index.html, package.json, postcss.config.js, tailwind.config.js, vite.config.js
    ├── public/
    │   ├── downloads/                  # briefready-extension-v1.0.0.zip + briefready-extension-meta.json (SHA-256)
    │   └── images/extension/           # 4 visual setup guide illustrations
    └── src/
        ├── main.jsx, index.css, App.jsx
        ├── api/client.js               # Centralized Fetch API wrapper
        ├── constants/projectTypes.js   # Project types, statuses, priorities, labels
        ├── utils/format.js             # Date/time formatting helpers
        ├── components/
        │   ├── layout/                 # Sidebar.jsx, TopBar.jsx
        │   ├── meetings/               # ScheduleMeetingModal.jsx, TranscriptImportPanel.jsx
        │   ├── pm/                     # ActivityTimeline, CommitmentsPanel, FeedbackPanel, LinksPanel, MilestonesPanel, TasksBoardPanel
        │   ├── projects/               # ChecklistPanel, ClientQuestionsPanel, ConversationForm, ProjectBriefPanel, RequirementReviewPanel
        │   └── ui/                     # AlertBanner, EmptyState, StatCard, StatusBadge
        └── pages/                      # 16 pages (15 active + unused ProjectHistoryPage.jsx)
```

---

## 13. Deployment and Execution Guide

### 13.1 Local Development (Windows — Verified Architecture)

**Prerequisites:**
- Windows 10/11
- Python `3.10+` (verified on `3.14.5`)
- Node.js `18+` & npm (verified on `v24.14.0` / `11.9.0`)
- Google Chrome / Chromium (for extension)
- Internet access once for installing dependencies and downloading the `small` Whisper model (~465 MB)

**Option A — Automated Setup & Launch:**
```powershell
git clone <your-repo-url> Brief-ready
cd Brief-ready
.\setup.bat          # Pass -SkipModelDownload to defer the ~465 MB model download
.\start-dev.bat      # Starts FastAPI (:8000) and Vite (:5173) in separate PowerShell windows
```

**Option B — Manual Setup & Verification:**
```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env

# Frontend
cd ..\frontend
npm.cmd install
Copy-Item .env.example .env

# Seed starter records (only when DB is empty) & download Whisper model
cd ..
.\backend\.venv\Scripts\python.exe scripts\seed_sample_data.py --if-empty
.\backend\.venv\Scripts\python.exe scripts\setup_whisper.py

# Start backend (Terminal 1)
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Start frontend (Terminal 2)
cd frontend
npm.cmd run dev
```

**Local URLs:**
- Home Page: `http://127.0.0.1:5173/`
- Workspace Overview: `http://127.0.0.1:5173/overview`
- Extension Setup Guide: `http://127.0.0.1:5173/help/extension`
- Privacy Policy: `http://127.0.0.1:5173/privacy`
- FastAPI Swagger Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

**Chrome Extension Installation & Packaging:**
- Load unpacked from `chrome-extension/` OR download `frontend/public/downloads/briefready-extension-v1.0.0.zip` (`32.2 KB`, 14 files, SHA-256 `5c7bb9f87864b648cf5e86b2e051de395af28a3359a2f1def18da1141a9721fb`) at `/help/extension`.
- Rebuild ZIP: `.\backend\.venv\Scripts\python.exe scripts\build_extension_zip.py`

### 13.2 Key Environment Variable Names

`APP_NAME`, `APP_ENV`, `APP_HOST`, `APP_PORT`, `DATABASE_URL`, `CORS_ORIGINS`, `FRONTEND_URL`, `SEED_SAMPLE_DATA_ON_EMPTY`, `VITE_API_BASE_URL`, `STT_PROVIDER`, `WHISPER_MODEL`, `WHISPER_DEVICE`, `WHISPER_COMPUTE_TYPE`, `WHISPER_LANGUAGE`, `WHISPER_MODEL_DIR`, `WHISPER_MIN_DISK_MB`, `RECORDINGS_DIR`, `MAX_RECORDING_UPLOAD_MB`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`.

### 13.3 Production Deployment Status

**Not implemented / Not verified.** There are no Dockerfiles, `docker-compose.yml`, Procfiles, cloud deployment manifests, or CI/CD workflows (`.github/`) in the repository. If BriefReady is later deployed beyond localhost, it will require:
1. Adding proper multi-user authentication & authorization before exposing any REST route.
2. Migrating from SQLite to PostgreSQL (with Alembic migrations enforcing all FKs).
3. Replacing daemon-thread Whisper processing with a durable job queue (e.g., Celery/RQ/ARQ + Redis) and encrypted object storage.
4. Hosting frontend (`npm run build` static output in `frontend/dist/`) behind HTTPS with updated `CORS_ORIGINS`, `FRONTEND_URL`, `GOOGLE_REDIRECT_URI`, and Chrome extension `host_permissions`.

---

## 14. Testing and Quality Assurance

### 14.1 Backend Test Inventory (`backend/tests/` — 9 files, 39 test functions)

| Test File | # Tests | Scope Covered | Status |
|---|---:|---|---|
| `test_api.py` | 4 | Health check, empty dashboard stats, project/source CRUD, 404 errors | Active |
| `test_ai_and_meet.py` | 4 | Gemini skip without key, mocked extraction & quote verification, Meet status & import | Active |
| `test_evaluation_suite.py` | 4 | Labelled extraction eval cases, invalid Gemini output, missing Meet transcript, e-commerce review/questions/brief/PDF E2E | Active |
| `test_google_meet_calendar.py` | 1 | Full OAuth callback, CSRF state, token refresh, calendar events, disconnect | Active |
| `test_meetings_phase_a.py` | 5 | Read-only scope reconnect flag, async conference polling, link refresh, client requirement, migration `0003` backup test | Active |
| `test_priority1_pm.py` | 4 | Workspace/client/project/PM CRUD, duplicate `external_ref`, non-destructive AI re-analysis, migration `0001` backup test | Active |
| `test_refinement_and_whisper.py` | 5 | Fresh-install `sample_seed`, non-overwrite guarantee, Whisper model status/disk check, stereo WAV split, upload dedupe & retry | Active |
| `test_transcript_import.py` | 6 | `.txt`/`.docx`/`.vtt` parsing, audio rejection, dedupe, pasted import, suggestion approval workflow, migration `0002` backup test | Active |
| `test_phase_c_live.py` | 6 | Legacy Deepgram config/URL/speaker tests, pairing auth, chunk idempotency, finalize endpoint, migration `0004` | **Stale / broken** (references removed `Settings` fields: `deepgram_api_key`, `deepgram_model`, `deepgram_language`, `stt_estimated_usd_per_minute`) |

### 14.2 Execution Commands

```powershell
# Backend test suite (recommended excluding stale legacy file until updated)
cd backend
.\.venv\Scripts\python.exe -m pytest -v --ignore=tests/test_phase_c_live.py

# Frontend production build verification
cd frontend
npm.cmd run build
```

*Historical verification noted prior to this read-only documentation audit:* 24 tests passed across the active core suites (`test_refinement_and_whisper.py`, `test_api.py`, `test_priority1_pm.py`, `test_meetings_phase_a.py`, `test_transcript_import.py`), frontend build succeeded (`dist/`), and extension JS syntax checks (`node --check`) passed. **Note:** `test_ai_and_meet.py`, `test_evaluation_suite.py`, `test_google_meet_calendar.py`, and `test_phase_c_live.py` were **not re-executed** during this read-only audit, so current pass/fail status for those four files is `"Not verified"`.

### 14.3 Untested Areas & Recommended Future Tests

- **Frontend tests:** Zero Vitest/Jest/React Testing Library unit tests and zero Playwright/Cypress E2E tests exist.
- **Live Chrome extension tests:** Automated tests for real Google Meet `tabCapture`, `AudioWorklet` downsampling, IndexedDB crash recovery, and audible pass-through do not exist.
- **Non-WAV transcription tests:** `.mp3`/`.m4a`/`.webm` uploads currently fail under `av==19.1.0` and have no test coverage.
- **Pairing/chunk/stop regression coverage:** Move still-valid tests (`test_extension_pairing_auth_and_revocation`, `test_persist_final_chunk_is_idempotent`, `test_finalize_meeting_transcript_and_stop_endpoint`, `test_migration_0004_preserves_pre0004_backup`) out of stale `test_phase_c_live.py` into active tests aligned with `faster-whisper`.

---

## 15. Technical Decision Record

All rationales below are **inferred directly from repository evidence** (not invented historical discussions).

| Decision | Problem | Chosen Approach | Alternatives | Benefits | Trade-offs / Limitations | Scalability Implications |
|---|---|---|---|---|---|---|
| **Frontend Stack** | Build a dense, responsive PM workspace quickly | React 18 + Vite 6 + Tailwind CSS 3 + React Router 7 | Next.js, Vue, Svelte | Zero SSR complexity, instant HMR, consistent matte design tokens | No built-in SSR/SEO, manual fetch client | Scales well as an SPA; add TanStack Query / TS if codebase grows. |
| **Backend Framework** | Serve REST APIs, Pydantic validation, uploads, and local ML inference | FastAPI + Uvicorn + SQLAlchemy 2.0 | Django, Node/Express, Flask | Python shares runtime with Faster-Whisper; automatic OpenAPI & Pydantic validation | Single-process GIL considerations | Good for local/small team; decouple ML worker for multi-tenant cloud. |
| **Database** | Zero-setup local relational persistence | SQLite (`briefready.db`) | PostgreSQL, MongoDB | Zero DB server install for 4 developers; easy file backups | Single-writer locking; legacy tables lack live FK DDL constraints | Must migrate to PostgreSQL for concurrent cloud users. |
| **AI Extraction Provider** | Turn messy transcripts into structured JSON | Google Gemini REST API (`generateContent`, JSON mode) | OpenAI GPT, local Ollama/Llama | High accuracy, native JSON mode, zero local GPU RAM required alongside Whisper | External internet + API key required; sends text transcripts off-device | Swap easily behind `_call_gemini_raw_json()` adapter. |
| **Speech-to-Text Engine** | Accurate, free, private meeting transcription | Local **Faster-Whisper `1.2.1` + CTranslate2 `4.9.4`** (`small` model, CPU `int8` default) | Deepgram (removed), OpenAI Whisper API, PyTorch Whisper | Zero recurring cost, works offline after 1-time download, fast quantized CPU inference | ~465 MB one-time download; CPU processing slower than cloud streaming; `av==19.1.0` non-WAV conflict | Requires dedicated GPU worker fleet if moving to SaaS. |
| **Audio Processing Mode** | Capture both speakers reliably without Meet bots | Chrome MV3 Extension + dual-channel stereo WAV + post-meeting processing | Live WebSocket streaming, calendar bots | Audible Meet playback, deterministic speaker separation (`Ch 0` vs `Ch 1`), zero `ffmpeg` needed for WAV | User must keep Chrome tab open & click Stop; no real-time captions | Ideal for local-first freelancers; mobile/Zoom/Teams would need separate capture. |
| **Background Job Queue** | Avoid blocking HTTP uploads during Whisper transcription | Daemon `threading.Thread` + `job.json` metadata | Celery/Redis, Dramatiq | Zero extra services to run on Windows laptops | Lost in-flight state on server restart; no distributed retries | Replace with DB-backed queue or Celery/ARQ for production. |
| **Google Integration** | Schedule Meet calls & optionally pull Meet transcripts | OAuth 2.0 + Calendar v3 + Meet v2 | Manual links only, third-party schedulers | Native Meet link provisioning with async polling | Needs GCP OAuth app config; Meet v2 transcripts require Workspace plans | Token storage must be encrypted for multi-user SaaS. |
| **Deployment Model** | Zero cloud cost for a 4-developer team | Strictly local-first (`localhost:5173` / `:8000`) | Cloud PaaS, Docker, Oracle Cloud | \$0 hosting cost, complete local privacy | Manual local launch per developer; no public multi-device access | Containerize and add auth only if commercializing. |
| **File Storage** | Store WAV recordings & Whisper weights | Local filesystem (`backend/recordings/`, `backend/models/`) | S3 / GCS / MinIO | Fast, zero-config local I/O, gitignored | No cross-device sync or automatic backups | Abstract storage behind an interface before moving to S3. |

---

## 16. Current Limitations and Future Roadmap

### 16.1 Known Limitations & Gaps (Verified)

1. **No web UI authentication / authorization:** Single local user only; unsafe for public internet exposure.
2. **Stale `test_phase_c_live.py` & dead `stt_provider.py`:** Deepgram leftovers reference removed `Settings` attributes (`deepgram_*`, `stt_estimated_usd_per_minute`).
3. **Non-WAV audio upload incompatibility:** `faster-whisper==1.2.1` + `av==19.1.0` fails with `TypeError` on `.mp3`, `.m4a`, `.webm`, `.ogg`, `.flac` (only 16 kHz mono/stereo WAV bypasses PyAV).
4. **Config vs. `.env.example` model mismatch:** `backend/app/core/config.py` defaults `GEMINI_MODEL` to `gemini-3.5-flash-lite`, while `.env.example` and service fallbacks specify `gemini-2.5-flash`.
5. **Minor legacy naming/styling artifacts:** `transcript_chunks.provider` defaults to `'deepgram'`; `live_transcription.py` titles finalized chunks `(Live Transcript)`; `review_service.py` PDF header uses legacy purple RGB `(109, 40, 217)`; `ProjectHistoryPage.jsx` is unused.
6. **Live SQLite FK gap:** `projects`, `google_oauth_tokens`, and `sources.client_id` lack enforced SQLite FK constraints on the migrated DB.
7. **In-memory state & daemon threads:** `_PENDING_STATES` (OAuth CSRF), `_active_threads` (Whisper jobs), and `job.json` do not survive crashes/restarts cleanly or scale across workers.
8. **Plaintext Google OAuth tokens in SQLite:** Acceptable locally, not hardened for multi-user hosting.
9. **Gemini prompt scaling & key transport:** Full transcripts sent in a single call (no chunking for multi-hour meetings); API key sent via URL query param instead of `x-goog-api-key` header.
10. **Chrome Web Store publication pending:** Prepared and audited, but not yet submitted/approved (\$5 developer fee, HTTPS Privacy Policy host, screencast, and Google review remain).
11. **Zero frontend/extension automated tests & zero CI/CD:** Only backend pytest tests exist.

### 16.2 Future Roadmap (Proposed — Not Yet Implemented)

- **Phase 1 — Stability & Bug Fixes:** Fix/remove `stt_provider.py` and update `test_phase_c_live.py`; pin `av<16` or add `ffmpeg` fallback for non-WAV uploads; align `GEMINI_MODEL` default; update `transcript_chunks.provider` default to `'faster-whisper'`, clean legacy `(Live Transcript)` strings, PDF header accent color, and remove unused `ProjectHistoryPage.jsx`; move Gemini API key to `x-goog-api-key` header.
- **Phase 2 — Product Improvements:** Dedicated narrative meeting summary generation, DOCX zip-bomb safety check, persistent DB table for transcription jobs (replacing `job.json`), richer search across transcripts/decisions, and Chrome Web Store publication.
- **Phase 3 — AI Improvements:** Map-reduce chunking for multi-hour transcripts, optional fully-local LLM adapter (e.g., Ollama) for 100% offline analysis, conversational project Q&A assistant (RAG), and speaker diarization on the remote client channel (`Ch 0`).
- **Phase 4 — Scalability & Production Readiness:** Multi-user auth (password hashing + sessions/JWT), PostgreSQL migration with enforced FKs, encrypted OAuth token storage, durable background job queue (Redis/ARQ or Celery), Docker Compose setup, GitHub Actions CI, and frontend/E2E Playwright tests.
- **Phase 5 — Advanced Capabilities:** Support for Zoom/Teams tab audio presets, automated email/in-app notifications for overdue tasks and finished transcriptions, client portal read-only share links, and invoicing/time-tracking integrations.

---

## 17. Final Project Summary

### 17.1 BriefReady in One Paragraph

**BriefReady** is a local-first, AI-assisted client and project management platform built for freelancers, consultants, and small agencies that turns client conversations and Google Meet calls into structured, evidence-backed project deliverables. It pairs a clean React + Tailwind SaaS dashboard and FastAPI + SQLite backend with a consent-first Manifest V3 Chrome extension that captures Meet tab audio and microphone audio on separate stereo channels, processes recordings **after the meeting** on-device with pinned **Faster-Whisper / CTranslate2**, and optionally leverages **Google Gemini** to propose verbatim-quote-verified requirements, tasks, decisions, commitments, and open client questions that update official project records only upon explicit human approval.

### 17.2 Concise Technical Specification Table

| Specification | Verified Value |
|---|---|
| **Product Name** | BriefReady |
| **Core Problem** | Scattered client requirements, verbal commitments, and feedback across calls & notes; costly/intrusive cloud meeting bots |
| **Target Audience** | Freelancers, independent consultants, small agencies |
| **Architecture** | Local-first SPA + REST API + SQLite + Chrome MV3 Extension + Local Whisper worker + Optional external Gemini / Google APIs |
| **Frontend Stack** | React `18.3.1`, Vite `6.0.5`, Tailwind CSS `3.4.17`, React Router `7.1.1`, Lucide React `0.468.0` (`16` pages, `19` components) |
| **Backend Stack** | Python `3.14.5`, FastAPI `0.168.3`, Uvicorn `0.58.0`, SQLAlchemy `2.1.10`, Alembic `1.20.1`, Pydantic `2.14.4`, `fpdf2` `2.9.0` |
| **Database** | SQLite (`backend/briefready.db`), **25 tables** (24 ORM models + `alembic_version`), head `0004_live_transcription` |
| **API Surface** | **95 REST endpoints** across 10 router modules under `/api` (plus `GET /` metadata) |
| **Local STT Engine** | `faster-whisper==1.2.1` + `ctranslate2==4.9.4`, pinned `small` model (`463.7 MB` cached), CPU `int8` default / CUDA `float16` auto |
| **External AI Provider** | Google Gemini REST API (`generateContent`, JSON mode, optional via `GEMINI_API_KEY`) |
| **Browser Extension** | Chrome Manifest V3 `v1.0.0`, stereo 16 kHz PCM16 WAV, IndexedDB buffer, release ZIP `32.2 KB` (not yet on CWS) |
| **Google Integrations** | OAuth 2.0 (CSRF `state`, refresh tokens), Calendar API v3 (scheduling & Meet links), Meet API v2 (completed transcript import) |
| **Automated Tests** | 9 pytest files (`39` test functions; 1 file stale after Deepgram removal); no frontend/E2E tests |
| **Local URLs** | Web UI `http://127.0.0.1:5173` · API `http://127.0.0.1:8000` · Docs `/docs` · Extension Guide `/help/extension` |
| **Current Maturity** | Feature-complete local-first MVP suitable for single-machine/team-dev use; not yet hardened for public multi-tenant cloud hosting |
| **Future Potential** | Strong foundation to evolve into a multi-user SaaS, add fully-local LLM analysis, client portals, and Chrome Web Store distribution |

---

## Appendix A: Glossary of Technical Terms

| Term | Plain-Language Meaning |
|---|---|
| **AudioWorklet** | Browser Web Audio API mechanism that processes raw audio samples on a dedicated high-priority thread without glitching the UI. |
| **CTranslate2** | Fast C++ inference engine used under the hood by Faster-Whisper to run quantized (`int8`/`float16`) Transformer models efficiently on CPU or GPU. |
| **CSRF `state`** | Random single-use token sent during OAuth login to verify that the callback redirect truly belongs to the user who initiated it. |
| **Dual-Channel Audio** | Recording two distinct sources into Left (Channel 0 = Meet tab/Client) and Right (Channel 1 = Microphone/You) of a single stereo file so speakers stay cleanly separated. |
| **Evidence Verification** | Backend check confirming an AI-quoted snippet (`exact_quotation`) actually appears verbatim inside the saved transcript text. |
| **Faster-Whisper** | Optimized re-implementation of OpenAI's Whisper speech recognition model running locally via CTranslate2. |
| **Human-in-the-Loop** | Design rule ensuring AI outputs stay `pending` suggestions until a human explicitly approves or dismisses them. |
| **Idempotency Key (`client_upload_id`)** | Unique ID attached to an upload so retries never create duplicate jobs or duplicate transcripts. |
| **IndexedDB** | Persistent in-browser database used by the Chrome extension to safely buffer audio chunks before uploading. |
| **Manifest V3 (MV3)** | Google Chrome's current extension architecture using service workers and offscreen documents instead of persistent background pages. |
| **Offscreen Document** | Hidden Chrome MV3 extension page that keeps `AudioContext`, microphone capture, and IndexedDB alive even when the popup is closed. |
| **ORM (Object-Relational Mapping)** | Layer (SQLAlchemy) that maps Python classes directly to SQLite tables and rows. |
| **Polarity** | BriefReady requirement label distinguishing normal asks (`requirement`) from explicit `exclusion`, `negation`, or `correction` statements. |
| **RMS (Root Mean Square)** | Average signal loudness metric used for real extension level meters and skipping silent channels before Whisper transcription. |
| **VAD (Voice Activity Detection)** | Filter inside Faster-Whisper (`vad_filter=True`) that skips silence to prevent hallucinated text and speed up transcription. |

---

## Appendix B: Final Implementation Status Summary & Repo Inconsistencies

### B.1 Verified Inconsistencies Across Code, Config, and Docs

| # | Area | Finding | Locations |
|---|---|---|---|
| 1 | **Gemini Default Model** | `Settings` defaults to `"gemini-3.5-flash-lite"`, while `.env.example`, `backend/.env.example`, and runtime fallbacks specify `"gemini-2.5-flash"`. | [`config.py`](file:///d:/Brief-ready/backend/app/core/config.py#L39), [`.env.example`](file:///d:/Brief-ready/.env.example#L35), [`ai_extraction.py`](file:///d:/Brief-ready/backend/app/services/ai_extraction.py#L536), [`transcript_service.py`](file:///d:/Brief-ready/backend/app/services/transcript_service.py#L140) |
| 2 | **Legacy Deepgram References** | `stt_provider.py` and `test_phase_c_live.py` reference removed `Settings` attributes (`deepgram_*`, `stt_estimated_usd_per_minute`); `transcript_chunks.provider` column default is still `'deepgram'`. | [`stt_provider.py`](file:///d:/Brief-ready/backend/app/services/stt_provider.py#L215-L223), [`test_phase_c_live.py`](file:///d:/Brief-ready/backend/tests/test_phase_c_live.py#L50-L74), [`models/live.py`](file:///d:/Brief-ready/backend/app/models/live.py#L42) |
| 3 | **Legacy "Live Transcript" Strings** | `finalize_meeting_transcript()` saves titles as `"(Live Transcript)"`, `file_format="live"`, and logs `"Finalized live transcript..."` despite the post-meeting architecture. | [`live_transcription.py`](file:///d:/Brief-ready/backend/app/services/live_transcription.py#L349-L380) |
| 4 | **PDF Header Accent Color** | `export_brief_pdf()` still uses purple RGB `(109, 40, 217)` rather than the muted slate-blue brand color (`#3b62b0`). | [`review_service.py`](file:///d:/Brief-ready/backend/app/services/review_service.py#L708) |
| 5 | **Unused Frontend Page** | `ProjectHistoryPage.jsx` remains on disk unreferenced; `/history` redirects to `/projects`. | [`App.jsx`](file:///d:/Brief-ready/frontend/src/App.jsx#L152), [`ProjectHistoryPage.jsx`](file:///d:/Brief-ready/frontend/src/pages/ProjectHistoryPage.jsx) |
| 6 | **DB Init vs. Alembic** | App startup calls `Base.metadata.create_all()` + `_ensure_sqlite_columns()` instead of `alembic upgrade head`. On the live DB, `projects`, `google_oauth_tokens`, and `sources.client_id` lack enforced SQLite FK constraints. | [`session.py`](file:///d:/Brief-ready/backend/app/db/session.py#L36-L80) |
| 7 | **Non-WAV PyAV Conflict** | `faster-whisper==1.2.1` invokes PyAV with `metadata_errors`, which `av==19.1.0` removed. WAV files work via `_load_wav_as_float32()`; other audio formats fail until fixed. | [`whisper_service.py`](file:///d:/Brief-ready/backend/app/services/whisper_service.py#L161-L173) |
| 8 | **Vite Proxy WebSocket Flag** | `vite.config.js` keeps `ws: true` on `/api` proxy even though WebSocket routes were removed from `live.py`. | [`vite.config.js`](file:///d:/Brief-ready/frontend/vite.config.js#L13) |

### B.2 High-Level Module Maturity Snapshot

- **Fully implemented (local-first):** Workspace/Clients/Projects/Tasks/Milestones/Feedback/Commitments/Links/Activity, Flat Project Workflow Navigation, Requirement Review & Conflict Resolution, Checklists, Client Questions, Project Brief & PDF Export, Meeting Scheduling, Google Calendar & Meet OAuth/Import, Manual Transcript Import (`.txt`/`.docx`/`.vtt`/pasted) & Approval Queue, Chrome Extension MV3 Dual-Channel Recorder (WAV), Safe Starter Seeding, Setup Guide & Privacy Policy.
- **Partially implemented:** Post-meeting Faster-Whisper transcription (WAV fully working; non-WAV blocked by PyAV version mismatch).
- **Planned / not implemented:** Web UI login/auth, AI chatbot, dedicated narrative meeting summaries, push/email notifications, frontend/E2E tests, Docker/CI/CD/cloud deployment, Chrome Web Store publication.
- **Broken / legacy inactive:** `stt_provider.py` (Deepgram), `test_phase_c_live.py`, in-memory `MeetingLiveHub`, unused `ProjectHistoryPage.jsx`.
