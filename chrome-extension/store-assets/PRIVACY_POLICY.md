# BriefReady Privacy Policy

**Last updated:** December 21, 2026  
**Applies to:** BriefReady Web Application and *BriefReady — Google Meet Recorder* Chrome Extension (v1.0.0)

> **Distribution Status:** Currently distributed as an unpacked developer release ZIP for local use. Not yet published or approved on the Chrome Web Store.

## 1. Audio Capture & Consent
- The extension captures **Google Meet tab audio (Channel 0)** and your selected **physical microphone (Channel 1)** only after you confirm participant consent and click **Start Recording**.
- A persistent red `REC` badge stays visible on the toolbar icon throughout recording.
- BriefReady never records silently and never captures unrelated browser tabs, browsing history, passwords, or keystrokes.

## 2. Buffering & Local Storage
- Audio chunks are temporarily buffered in Chrome **IndexedDB** during active recording so recordings survive transient upload issues.
- Once your configured local BriefReady backend (`http://127.0.0.1:8000`) confirms upload receipt, the temporary IndexedDB buffer is cleared.
- Uploaded recordings (`.wav`), transcripts, clients, projects, tasks, and briefs are stored locally on your machine in `backend/recordings/` and SQLite (`backend/briefready.db`).

## 3. Backend Post-Meeting Transcription (Groq Whisper API)
- Meeting audio is transcribed **after the meeting ends** via your BriefReady backend calling the **Groq Whisper API** (`whisper-large-v3`) using a server-side `GROQ_API_KEY`. No API keys are stored in the extension or browser, and no local transcription models are downloaded.
- Raw meeting audio is never streamed or uploaded to cloud speech-to-text services.

## 4. External AI Analysis (Google Gemini API)
- If a developer sets `GEMINI_API_KEY` in `backend/.env`, **text transcripts only** (never raw audio) are sent directly from the developer's local backend to the **Google Gemini API** to extract draft requirements, tasks, decisions, commitments, and open questions.
- Gemini requires internet access and each developer's own API key.
- Extracted items are saved as **pending suggestions** and do not modify project records until explicitly approved by a user.
- If Gemini is unavailable or unconfigured, transcripts remain safely stored locally and can be analyzed later.
- The Chrome extension contains **zero** Gemini API keys.

## 5. Google OAuth & Limited Use Compliance
- Optional Google Calendar & Meet OAuth tokens are stored exclusively server-side on the local backend (`google_oauth_tokens` table) and never transmitted to the Chrome extension.
- Use of information received from Google APIs adheres to the **Google API Services User Data Policy**, including **Limited Use** requirements. Data is never sold, used for advertising, or used to train generalized AI models.

## 6. Data Deletion & Controls
- Disconnect the extension anytime via **Settings → Disconnect** in the popup or **Meetings → Revoke** in BriefReady.
- Disconnect Google OAuth anytime from the **Google Meet** page.
- Delete local recordings and database files (`backend/recordings/`, `backend/briefready.db`) to permanently remove all stored data.

## 7. Security
- Manifest V3 extension with no remotely hosted executable code, no obfuscated code, and no embedded secrets.
- Local backend communication uses `http://127.0.0.1:8000` / `http://localhost:8000`. Any future remote deployment must enforce **HTTPS (TLS 1.2+)**.
