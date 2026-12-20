# BriefReady

BriefReady is an AI-powered Project Intelligence Assistant that converts client conversations into structured project briefs with evidence-backed requirements.

> **Current Phase:** Foundation & functional dashboard. AI requirement extraction and Google Meet OAuth/API integration are intentionally **not** implemented yet — all metrics reflect real SQLite database records with zero fake AI output.

## Tech Stack

- **Frontend:** React 18, Vite 6, Tailwind CSS 3, Lucide React, React Router
- **Backend:** Python, FastAPI, Pydantic v2, Uvicorn
- **Database & ORM:** SQLite, SQLAlchemy 2.0

## Project Structure

```text
Brief-Ready/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # health, dashboard, projects & sources endpoints
│   │   ├── core/             # Environment configuration
│   │   ├── db/               # SQLAlchemy Base, engine, session, init_db
│   │   ├── models/           # Project, Source, Requirement, EvidenceReference, Approval
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Project & dashboard business logic
│   │   └── main.py           # FastAPI entry point
│   ├── tests/                # Pytest API integration tests
│   ├── .env.example
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/              # Backend API client
│   │   ├── components/       # Sidebar, TopBar, StatCard, StatusBadge, forms
│   │   ├── constants/        # Project & source types
│   │   ├── pages/            # Dashboard, Create Project, Conversation Input,
│   │   │                     # Google Meet, Project History, Project Detail, Settings
│   │   └── utils/            # Date formatting helpers
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.js
├── .env.example
├── .gitignore
├── package.json
├── start-dev.bat
└── start-dev.ps1
```

## API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service and SQLite connectivity check |
| `GET` | `/api/dashboard/stats` | Real counts for projects, sources, requirements, missing info, conflicts, and approvals |
| `GET` | `/api/projects` | List projects (`?search=` and `?project_type=` filters supported) |
| `POST` | `/api/projects` | Create a project and optionally save an initial client conversation |
| `GET` | `/api/projects/{id}` | Retrieve full project details with sources, requirements, and approvals |
| `PATCH` | `/api/projects/{id}` | Update project metadata/status |
| `DELETE` | `/api/projects/{id}` | Delete a project and cascade related records |
| `GET` | `/api/projects/{id}/sources` | List saved source conversations for a project |
| `POST` | `/api/projects/{id}/sources` | Save a new source conversation to a project |

Interactive API docs are available at `http://127.0.0.1:8000/docs` when the backend is running.

## Quick Start (Windows)

Run `start-dev.bat` (or `./start-dev.ps1` in PowerShell) to automatically install missing dependencies and launch both servers.

### Manual Setup

#### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

#### 2. Frontend

```powershell
cd frontend
npm.cmd install
Copy-Item .env.example .env
npm.cmd run dev
```

Open `http://127.0.0.1:5173` in your browser.

## Testing

```powershell
# Backend tests (isolated temp SQLite database)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build check
cd frontend
npm.cmd run build
```

## Database Models

All 5 SQLite tables are created automatically on FastAPI startup:

- `projects`
- `sources`
- `requirements`
- `evidence_references`
- `approvals`

## Unfinished / Next Phase

- AI requirement extraction pipeline (with missing-info & conflict detection)
- Evidence reference linking from extracted requirements to exact source spans
- Approval workflow actions (create/update approval decisions)
- Google Meet OAuth 2.0 & transcript import integration
- Authentication / multi-user workspaces
