# Online deployment on Render

The root Dockerfile builds the React app and serves it with FastAPI on one URL.
The deployment uses a new database by default. Local databases and recordings are excluded from the image.

## Create the service

1. Commit `Dockerfile`, `.dockerignore`, and the changes to `backend/app/main.py` on a branch in the shared repository. Ask the repository owner to merge the branch if required.
2. In Render, choose **New → Web Service**, connect the repository, and select that branch.
3. Choose **Docker** as the runtime and the repository root as the root directory. Render uses the root `Dockerfile`.
4. Choose an instance plan. A free instance is suitable for a temporary demo and can sleep when idle. Local data on it can disappear on restart or redeploy. A paid instance with a persistent disk is needed for lasting SQLite data and recordings.
5. Deploy. Open the provided `onrender.com` URL. The API health endpoint is `/api/health`.

## Persistent data

For a paid service, attach a disk mounted at `/var/data` and set these environment variables in Render before deploying:

```text
DATABASE_URL=sqlite:////var/data/briefready.db
RECORDINGS_DIR=/var/data/recordings
WHISPER_MODEL_DIR=/var/data/models/whisper
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
SEED_SAMPLE_DATA_ON_EMPTY=false
```

Set these environment variables in **Render → Service → Environment** (never commit secrets to Git):

```text
APP_ENV=production
LOCAL_WHISPER_ENABLED=false
SEED_SAMPLE_DATA_ON_EMPTY=true
GEMINI_API_KEY=<your-gemini-api-key>
GEMINI_MODEL=gemini-3.5-flash-lite
GOOGLE_CLIENT_ID=<your-google-oauth-client-id>
GOOGLE_CLIENT_SECRET=<your-google-oauth-client-secret>
FRONTEND_URL=https://<your-service>.onrender.com
GOOGLE_REDIRECT_URI=https://<your-service>.onrender.com/api/integrations/google-meet/callback
```

*Note:* If `FRONTEND_URL` or `GOOGLE_REDIRECT_URI` are omitted, BriefReady automatically falls back to Render's injected `RENDER_EXTERNAL_URL`.

### Google Cloud Console checklist for Render

1. Enable **Google Calendar API** and **Google Meet REST API**.
2. Under **Credentials → OAuth 2.0 Client ID → Authorized redirect URIs**, add:
   `https://<your-service>.onrender.com/api/integrations/google-meet/callback`
3. If your OAuth consent screen is in **Testing** mode, add the Google account(s) that will sign in under **Test users**.

### Security note

- `GEMINI_API_KEY` is used strictly server-side via the `x-goog-api-key` HTTP header (never sent in URL query params, logs, or frontend bundles).
- On a free Render instance, the SQLite database resets after sleep/restart and re-seeds sample data automatically (`SEED_SAMPLE_DATA_ON_EMPTY=true`). Attach a paid disk mounted at `/var/data` (with `DATABASE_URL=sqlite:////var/data/briefready.db`) for persistent storage.
- Local Faster-Whisper transcription is intentionally disabled on Render (`LOCAL_WHISPER_ENABLED=false`) to prevent memory crashes from downloading local model weights. All other features (clients, projects, tasks, milestones, feedback, commitments, requirements, checklists, client questions, PDF export, manual `.txt`/`.docx`/`.vtt`/pasted transcript import, Google Calendar/Meet OAuth, and Gemini AI analysis) work online identically to localhost.

BriefReady was originally designed for local use. Use fictional data for a public classroom demo. Review the app's suitability for shared use before entering real client information. The browser extension was originally designed for a local backend and may need separate adaptation for a hosted URL.

Render documentation: https://render.com/docs/web-services and https://render.com/docs/disks
