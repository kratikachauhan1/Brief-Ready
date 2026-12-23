# Launches BriefReady Backend (FastAPI) and Frontend (Vite) locally
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$venvPython = Join-Path $backendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
  Write-Host "Backend virtual environment missing. Running setup automatically..." -ForegroundColor Yellow
  & (Join-Path $root "setup.ps1")
}

if (-not (Test-Path (Join-Path $frontendDir "node_modules"))) {
  Write-Host "Frontend dependencies missing. Installing now..." -ForegroundColor Yellow
  npm.cmd --prefix $frontendDir install
}

if (-not (Test-Path (Join-Path $backendDir ".env"))) {
  Copy-Item (Join-Path $backendDir ".env.example") (Join-Path $backendDir ".env")
  Write-Host "Created backend\.env from backend\.env.example." -ForegroundColor Yellow
}

if (-not (Test-Path (Join-Path $frontendDir ".env"))) {
  Copy-Item (Join-Path $frontendDir ".env.example") (Join-Path $frontendDir ".env")
  Write-Host "Created frontend\.env from frontend\.env.example." -ForegroundColor Yellow
}

Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$backendDir'; & '$venvPython' -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$frontendDir'; npm.cmd run dev"

Write-Host ""
Write-Host "BriefReady starting locally:" -ForegroundColor Green
Write-Host "  Web App:     http://127.0.0.1:5173"
Write-Host "  Backend API: http://127.0.0.1:8000/docs"
Write-Host "  Extension:   http://127.0.0.1:5173/help/extension"
