# Launches BriefReady Backend (FastAPI) and Frontend (Vite) in separate terminals
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$venvPython = Join-Path $backendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
  Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
  python -m venv (Join-Path $backendDir ".venv")
  & $venvPython -m pip install -r (Join-Path $backendDir "requirements.txt")
}

if (-not (Test-Path (Join-Path $frontendDir "node_modules"))) {
  Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
  npm.cmd --prefix $frontendDir install
}

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$backendDir'; & '$venvPython' -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$frontendDir'; npm.cmd run dev"

Write-Host "BriefReady starting:" -ForegroundColor Green
Write-Host "  Backend API: http://127.0.0.1:8000 (docs: http://127.0.0.1:8000/docs)"
Write-Host "  Frontend UI: http://127.0.0.1:5173"
