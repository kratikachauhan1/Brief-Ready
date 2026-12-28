# Chrome Extension Permission Justifications (Manifest V3)

Every permission requested in `chrome-extension/manifest.json` (v1.0.0) has been audited and limited strictly to what is required for post-meeting Google Meet recording.

## API Permissions (`permissions`)

| Permission | Why It Is Strictly Required |
| --- | --- |
| `tabCapture` | Calls `chrome.tabCapture.getMediaStreamId({ targetTabId })` inside a user-gesture click to capture remote participant audio from the active Google Meet tab (Channel 0) while routing playback back to speakers so the call stays audible. |
| `offscreen` | Creates a dedicated offscreen document (`offscreen.html`) using reason `USER_MEDIA` so dual-channel Web Audio capture, WAV encoding, and IndexedDB chunk buffering continue reliably even when the user closes the popup or switches tabs during a call. |
| `activeTab` | Grants temporary user-invoked access to the currently focused Google Meet tab so `tabCapture` succeeds immediately when the user clicks **Start Recording**. |
| `storage` | Persists the user's revocable pairing token, configured local backend/frontend URLs, selected physical microphone ID (`chrome.storage.local`), and active recording lifecycle state across popup opens/closes (`chrome.storage.session`). |
| `tabs` | Reads the active tab URL solely to verify whether the user is on a `https://meet.google.com/*` call before enabling recording, monitors tab closure (`onRemoved`) to stop & finalize cleanly if the Meet tab closes, and opens BriefReady Help/Privacy/Meeting pages in new tabs on button click. |

## Host Permissions (`host_permissions`)

| Pattern | Justification |
| --- | --- |
| `https://meet.google.com/*` | Restricts tab detection and user-initiated audio capture strictly to Google Meet call tabs. |
| `http://127.0.0.1:8000/*` | Connects to the developer's local BriefReady FastAPI backend for pairing, listing scheduled meetings, uploading finalized post-meeting WAV recordings, and polling Groq Whisper transcription job status. |
| `http://localhost:8000/*` | Same local backend support when accessed via `localhost` instead of `127.0.0.1`. |

## Explicitly NOT Requested
- No `<all_urls>` permission
- No `cookies` or `history` permission
- No `scripting` or `content_scripts` injection into Meet DOM
- No `webRequest` interception
- No `identity` or OAuth tokens in the extension
- No remotely hosted code or `unsafe-eval`
