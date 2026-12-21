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

Set `FRONTEND_URL` to the service URL if using features that generate frontend links. Optional Gemini and Google Calendar credentials can be configured in the Render environment for those integrations. Model weights download separately on first use. Transcription needs adequate CPU, memory, disk space, and time. A small free instance may be insufficient.

BriefReady was originally designed for local use. Use fictional data for a public classroom demo. Review the app's suitability for shared use before entering real client information. The browser extension was originally designed for a local backend and may need separate adaptation for a hosted URL.

Render documentation: https://render.com/docs/web-services and https://render.com/docs/disks
