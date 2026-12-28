# BriefReady — Google Meet Recorder (Chrome Extension v1.0.0)

Manifest V3 Chrome extension that captures **Google Meet tab audio** (remote participants, Channel 0) and **your physical microphone** (Channel 1) as separate channels, buffers the recording safely in IndexedDB, and uploads a finalized 16 kHz stereo `.wav` recording to your **BriefReady backend** for **post-meeting Groq Whisper API transcription** (`whisper-large-v3`).

## Key Features
- **Post-meeting workflow:** No live transcription streaming required, zero cloud STT keys in the extension.
- **Unmuted playback:** Meet audio is passed straight back to your speakers/headphones during recording.
- **Loopback protection:** Automatically detects and skips Windows loopback devices (`Stereo Mix`, `VB-Audio`, etc.).
- **Crash-safe buffering & duplicate prevention:** Stores PCM chunks in IndexedDB until your local backend confirms upload receipt using an idempotency key (`client_upload_id`).
- **Explicit consent:** Recording cannot start without checking participant consent; includes a one-click Meet chat notice copy button.
- **11 clear status states:** Not connected, Connected (no meeting), Meeting detected, Ready to record, Recording, Recording stopped, Uploading, Transcription queued, Transcription processing, Transcription completed, Failed (retry available).

## Local Installation (Unpacked)
1. Open Chrome and go to `chrome://extensions`.
2. Toggle **Developer mode** ON (top right).
3. Click **Load unpacked** and select this folder (or the extracted release ZIP folder containing `manifest.json`).
4. Pin **BriefReady — Google Meet Recorder** to your Chrome toolbar.
5. Open BriefReady (`http://127.0.0.1:5173/meetings`), click **Generate Pairing Code**, and connect the extension popup.
6. Click **Mic Setup** once to grant microphone permission and select your real microphone.

## Full Guide & Troubleshooting
See the `/extension` page inside BriefReady or the repository root `README.md`.

## Chrome Web Store Readiness
Store listing copy, privacy policy, permission justifications, data disclosure, and promotional assets are kept in `chrome-extension/store-assets/` (excluded from the production ZIP).
