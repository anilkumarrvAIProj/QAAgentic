# setup.ps1 — QA Agent Pipeline setup for Windows
# Usage: Right-click → Run with PowerShell  (or: .\setup.ps1)
param([switch]$Docker, [switch]$Local)

$ErrorActionPreference = "Stop"

function Write-Info    { Write-Host "[INFO]  $args" -ForegroundColor Cyan }
function Write-Success { Write-Host "[OK]    $args" -ForegroundColor Green }
function Write-Warn    { Write-Host "[WARN]  $args" -ForegroundColor Yellow }
function Write-Err     { Write-Host "[ERROR] $args" -ForegroundColor Red; exit 1 }

Write-Host ""
Write-Host "╔══════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║    QA Agent Pipeline — Enterprise v4.0   ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# ── .env setup ────────────────────────────────────────────────────────────────
if (-not (Test-Path ".env")) {
    Write-Info "Creating .env from .env.example..."
    Copy-Item ".env.example" ".env"
    Write-Success ".env created"
    Write-Host ""
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow
    Write-Host "  ACTION REQUIRED: Open .env and set:"      -ForegroundColor Yellow
    Write-Host "  ANTHROPIC_API_KEY=sk-ant-api03-your-key"  -ForegroundColor Yellow
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow
    Write-Host ""
    Read-Host "  Press Enter after editing .env to continue"
    Write-Host ""
} else {
    Write-Success ".env already exists"
}

# Validate key
$envContent = Get-Content ".env" -Raw
if ($envContent -match "sk-ant-api03-your-key-here") {
    Write-Err "ANTHROPIC_API_KEY is still the placeholder. Edit .env first."
}
if (-not ($envContent -match "ANTHROPIC_API_KEY=sk-ant-")) {
    Write-Err "ANTHROPIC_API_KEY not set or invalid format in .env"
}
Write-Success "ANTHROPIC_API_KEY looks valid"
Write-Host ""

# ── Mode selection ────────────────────────────────────────────────────────────
$hasDocker = $null -ne (Get-Command docker -ErrorAction SilentlyContinue)
$hasPython = $null -ne (Get-Command python -ErrorAction SilentlyContinue)
$hasNode   = $null -ne (Get-Command node -ErrorAction SilentlyContinue)

if ($Docker -or ($hasDocker -and -not $Local)) {
    Write-Info "Starting with Docker Compose..."

    try { docker info | Out-Null }
    catch { Write-Err "Docker daemon not running. Start Docker Desktop." }

    docker-compose up --build -d
    Write-Host ""
    Write-Info "Waiting for services..."
    Start-Sleep 8

    Write-Host ""
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
    Write-Host "  ✅  QA Agent Pipeline is running!"        -ForegroundColor Green
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
    Write-Host ""
    Write-Host "  App:      http://localhost:3000"    -ForegroundColor Cyan
    Write-Host "  API:      http://localhost:8000"    -ForegroundColor Cyan
    Write-Host "  API Docs: http://localhost:8000/docs" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Logs:  docker-compose logs -f"  -ForegroundColor Yellow
    Write-Host "  Stop:  docker-compose down"      -ForegroundColor Yellow

} else {
    # Local mode
    if (-not $hasPython) { Write-Err "Python 3.11+ required. Install from python.org" }
    if (-not $hasNode)   { Write-Err "Node.js 18+ required. Install from nodejs.org" }

    Write-Info "Setting up Python backend..."
    Set-Location backend

    if (-not (Test-Path "venv")) {
        python -m venv venv
        Write-Success "Virtual environment created"
    }

    .\venv\Scripts\Activate.ps1
    pip install --upgrade pip -q
    pip install -r requirements.txt -q
    Write-Success "Backend dependencies installed"

    Copy-Item "..\\.env" ".env" -Force
    Write-Info "Running tests..."
    python -m pytest tests/ -q
    Write-Success "All tests passed"

    Set-Location ..\frontend
    if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
    npm install --silent
    Write-Success "Frontend dependencies installed"
    Set-Location ..

    Write-Host ""
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
    Write-Host "  ✅  Setup complete!" -ForegroundColor Green
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
    Write-Host ""
    Write-Host "  To start:"
    Write-Host "  Terminal 1 (backend):"   -ForegroundColor Yellow
    Write-Host "    cd backend && .\venv\Scripts\Activate.ps1 && uvicorn main:app --reload --port 8000"
    Write-Host ""
    Write-Host "  Terminal 2 (frontend):"  -ForegroundColor Yellow
    Write-Host "    cd frontend && npm run dev"
    Write-Host ""
    Write-Host "  Frontend: http://localhost:5173" -ForegroundColor Cyan
    Write-Host "  Backend:  http://localhost:8000" -ForegroundColor Cyan
}
