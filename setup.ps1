# One-command Windows setup for BriefReady (all 4 developers)
# Creates venv, installs backend & frontend dependencies,
# copies .env templates if missing, and seeds initial data if DB is empty.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$venvPython = Join-Path $backendDir ".venv\Scripts\python.exe"

Write-Host "=== BriefReady Local Setup ===" -ForegroundColor Cyan

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  Write-Host "ERROR: Python 3.10+ not found on PATH. Install Python and retry." -ForegroundColor Red
  exit 1
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
  Write-Host "ERROR: Node.js / npm not found on PATH. Install Node.js 18+ and retry." -ForegroundColor Red
  exit 1
}

# 1. Backend virtual environment + dependencies (FastAPI, SQLAlchemy, PyAV, NumPy, etc.)
if (-not (Test-Path $venvPython)) {
  Write-Host "[1/4] Creating Python virtual environment in backend\.venv..." -ForegroundColor Cyan
  python -m venv (Join-Path $backendDir ".venv")
}
Write-Host "[1/4] Installing backend Python packages..." -ForegroundColor Cyan
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $backendDir "requirements.txt")

# 2. Environment templates (never overwrite existing .env files!)
Write-Host "[2/4] Checking environment config files..." -ForegroundColor Cyan
if (-not (Test-Path (Join-Path $backendDir ".env"))) {
  Copy-Item (Join-Path $backendDir ".env.example") (Join-Path $backendDir ".env")
  Write-Host "  Created backend\.env from example (add your own GROQ_API_KEY / GEMINI_API_KEY / Google OAuth)."
} else {
  Write-Host "  Keeping existing backend\.env."
}
if (-not (Test-Path (Join-Path $frontendDir ".env"))) {
  Copy-Item (Join-Path $frontendDir ".env.example") (Join-Path $frontendDir ".env")
  Write-Host "  Created frontend\.env from example."
} else {
  Write-Host "  Keeping existing frontend\.env."
}

# 3. Frontend packages
Write-Host "[3/4] Installing frontend packages..." -ForegroundColor Cyan
npm.cmd --prefix $frontendDir install

# 4. Initialize SQLite database & seed starter records ONLY if empty
Write-Host "[4/4] Initializing SQLite database (safe if-empty seed)..." -ForegroundColor Cyan
& $venvPython (Join-Path $root "scripts\seed_sample_data.py") --if-empty

Write-Host ""
Write-Host "Setup complete! Add GROQ_API_KEY to backend\.env for audio transcription." -ForegroundColor Green
Write-Host "Launch BriefReady with: .\start-dev.bat" -ForegroundColor Green
Write-Host "  Web App:     http://127.0.0.1:5173"
Write-Host "  Backend API: http://127.0.0.1:8000/docs"
Write-Host "  Extension:   http://127.0.0.1:5173/help/extension"
