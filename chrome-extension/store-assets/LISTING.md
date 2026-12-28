# Chrome Web Store Listing Draft — BriefReady

> **Publication Status:** **NOT PUBLISHED** on the Chrome Web Store. Prepared for future developer registration and Google review. Do not claim Web Store approval until review passes.

## Title
**BriefReady — Google Meet Recorder** (35 / 45 characters)

## Short Description
**Record Google Meet calls into separate channels and transcribe locally in BriefReady after the meeting.** (104 / 132 characters)

## Detailed Description
BriefReady — Google Meet Recorder helps freelancers and small agencies capture client calls without cloud bots or per-minute transcription fees.

1. Pair the extension once with your local BriefReady workspace using a 6-character code.
2. Open your Google Meet tab in Chrome.
3. Confirm participant recording consent inside the popup.
4. Click **Start Recording** — remote Meet audio and your microphone are captured on separate channels while playback stays audible.
5. Click **Stop Recording** when the call ends. The finalized stereo WAV uploads to your BriefReady backend (`http://127.0.0.1:8000`) for **post-meeting Groq Whisper API transcription** (`whisper-large-v3`).
6. Review the timestamped transcript and optional Gemini-extracted suggestions inside BriefReady, then approve items to update your project.

## Category
Productivity

## Support & Installation
- In-app guide: `/help/extension`
- Privacy policy: `/privacy` (`chrome-extension/store-assets/PRIVACY_POLICY.md`)
- Versioning: SemVer in `manifest.json` (`1.0.0`). Rebuild ZIP & SHA-256 via `scripts/build_extension_zip.py`.

## Outstanding Publication Requirements
1. Register a Chrome Web Store Developer Account (\$5 USD one-time fee).
2. Host a public HTTPS Privacy Policy URL and verified support email.
3. Update `host_permissions` to HTTPS-only if supporting non-localhost backends.
4. Record a compliance demo video and submit for manual Google review.
