# Chrome Web Store Data Collection Disclosure

Prepared for Chrome Web Store Developer Dashboard — Privacy Practices tab.

## Single Purpose Statement
*BriefReady — Google Meet Recorder* records a user-selected Google Meet tab and microphone after explicit participant consent and uploads the finalized recording to the user's configured local BriefReady backend for post-meeting local transcription.

## Data Types Collected / Handled

| Category | Collected? | Purpose & Destination |
| --- | --- | --- |
| Audio (tab audio + microphone) | **Yes (user-initiated only)** | Captured only during active recording after consent confirmation. Temporarily buffered in IndexedDB, uploaded to the user's configured BriefReady backend, and transcribed server-side via Groq Whisper API (`whisper-large-v3`). Never sold; no API keys exist in the extension. |
| Authentication information (extension pairing token) | **Yes (local bearer token)** | Stored in `chrome.storage.local` to authenticate API requests to the user's local BriefReady backend. Revocable at any time. No Google OAuth passwords or tokens are stored in the extension. |
| Website content / URL | **Google Meet tab URL only** | Checked solely to detect an active `https://meet.google.com/*` meeting tab. Never logged to external analytics or third parties. |
| Personally identifiable info | **Minimal** | Displays workspace name and local account label returned by `/api/extension/whoami`. |
| Browsing history, financial info, health info, location, keystrokes | **No** | Never collected. |

## Mandatory Certifications
- Does **not** sell or transfer user data to third parties outside approved core functionality.
- Does **not** use user data for advertising or creditworthiness.
- Does **not** use Google Workspace / Meet data to train generalized AI/ML models.
- Complies with the Chrome Web Store User Data Policy and Limited Use requirements.
