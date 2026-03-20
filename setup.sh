#!/usr/bin/env bash
# setup.sh — One-command local setup for QA Agent Pipeline
# Usage: chmod +x setup.sh && ./setup.sh
set -euo pipefail

GREEN='\033[0;32m'; CYAN='\033[0;36m'; RED='\033[0;31m'; YELLOW='\033[1;33m'; NC='\033[0m'

info()    { echo -e "${CYAN}[INFO]${NC}  $1"; }
success() { echo -e "${GREEN}[OK]${NC}    $1"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $1"; }
error()   { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

echo ""
echo -e "${CYAN}╔══════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║    QA Agent Pipeline — Enterprise v4.0   ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════╝${NC}"
echo ""

# ── Check prerequisites ──────────────────────────────────────────────────────
info "Checking prerequisites…"

check_cmd() {
  if command -v "$1" &>/dev/null; then
    success "$1 found ($(command -v "$1"))"
  else
    warn "$1 not found — $2"
    return 1
  fi
  return 0
}

HAS_DOCKER=true
HAS_PYTHON=true
HAS_NODE=true

check_cmd docker      "Docker Desktop required for Docker mode" || HAS_DOCKER=false
check_cmd python3     "Python 3.11+ required for local mode"    || HAS_PYTHON=false
check_cmd node        "Node.js 18+ required for local mode"     || HAS_NODE=false

echo ""

# ── .env setup ───────────────────────────────────────────────────────────────
if [ ! -f .env ]; then
  info "Creating .env from .env.example…"
  cp .env.example .env
  success ".env created"
  echo ""
  echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo -e "${YELLOW}  ACTION REQUIRED: Edit .env and set:${NC}"
  echo -e "${YELLOW}  ANTHROPIC_API_KEY=sk-ant-api03-your-key${NC}"
  echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo ""
  read -p "  Press Enter after editing .env to continue, or Ctrl+C to exit…"
  echo ""
else
  success ".env already exists"
fi

# Validate API key is set
if grep -q "^ANTHROPIC_API_KEY=sk-ant-api03-your-key-here$" .env; then
  error "ANTHROPIC_API_KEY is still the placeholder value. Edit .env first."
fi
if ! grep -q "^ANTHROPIC_API_KEY=sk-ant-" .env; then
  error "ANTHROPIC_API_KEY not set or invalid format in .env. Must start with sk-ant-"
fi
success "ANTHROPIC_API_KEY looks valid"
echo ""

# ── Choose mode ───────────────────────────────────────────────────────────────
if [ "$HAS_DOCKER" = true ]; then
  echo -e "Choose setup mode:"
  echo -e "  ${CYAN}[1]${NC} Docker Compose (recommended — everything in containers)"
  echo -e "  ${CYAN}[2]${NC} Local dev     (Python venv + Node, hot reload)"
  echo ""
  read -p "  Enter 1 or 2 [default: 1]: " MODE
  MODE="${MODE:-1}"
else
  warn "Docker not found — falling back to local dev mode"
  MODE="2"
fi

echo ""

# ── DOCKER MODE ───────────────────────────────────────────────────────────────
if [ "$MODE" = "1" ]; then
  info "Starting with Docker Compose…"

  # Check Docker daemon is running
  if ! docker info &>/dev/null; then
    error "Docker daemon is not running. Start Docker Desktop and try again."
  fi

  info "Building and starting all services (backend + frontend + redis)…"
  docker-compose up --build -d

  echo ""
  info "Waiting for services to be healthy…"
  sleep 5

  # Health check
  RETRIES=12
  for i in $(seq 1 $RETRIES); do
    if curl -sf http://localhost:8000/api/health &>/dev/null; then
      success "Backend is healthy"
      break
    fi
    if [ "$i" -eq "$RETRIES" ]; then
      warn "Backend health check timed out. Check: docker-compose logs backend"
    else
      echo -n "."
      sleep 3
    fi
  done

  echo ""
  echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo -e "${GREEN}  ✅  QA Agent Pipeline is running!${NC}"
  echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo ""
  echo -e "  App:      ${CYAN}http://localhost:3000${NC}"
  echo -e "  API:      ${CYAN}http://localhost:8000${NC}"
  echo -e "  API Docs: ${CYAN}http://localhost:8000/docs${NC}"
  echo ""
  echo -e "  Logs:     ${YELLOW}docker-compose logs -f${NC}"
  echo -e "  Stop:     ${YELLOW}docker-compose down${NC}"
  echo ""

# ── LOCAL DEV MODE ────────────────────────────────────────────────────────────
elif [ "$MODE" = "2" ]; then
  [ "$HAS_PYTHON" = false ] && error "Python 3 is required. Install from python.org"
  [ "$HAS_NODE"   = false ] && error "Node.js 18+ is required. Install from nodejs.org"

  # Check Python version
  PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
  PY_MAJ=$(echo "$PY_VER" | cut -d. -f1)
  PY_MIN=$(echo "$PY_VER" | cut -d. -f2)
  if [ "$PY_MAJ" -lt 3 ] || ([ "$PY_MAJ" -eq 3 ] && [ "$PY_MIN" -lt 11 ]); then
    error "Python 3.11+ required. Found $PY_VER"
  fi
  success "Python $PY_VER found"

  # ── Backend setup ──────────────────────────────────────────────────────────
  info "Setting up Python backend…"
  cd backend

  if [ ! -d "venv" ]; then
    python3 -m venv venv
    success "Virtual environment created"
  else
    info "Virtual environment already exists"
  fi

  # shellcheck disable=SC1091
  source venv/bin/activate
  pip install --upgrade pip -q
  pip install -r requirements.txt -q
  success "Backend dependencies installed"

  # Run tests
  info "Running backend tests…"
  ANTHROPIC_API_KEY=$(grep "^ANTHROPIC_API_KEY=" ../.env | cut -d= -f2-) \
  APP_SECRET_KEY=$(grep "^APP_SECRET_KEY=" ../.env | cut -d= -f2- 2>/dev/null || echo "dev-secret-key") \
  APP_API_KEY=$(grep "^APP_API_KEY=" ../.env | cut -d= -f2- 2>/dev/null || echo "dev-api-key") \
  ALLOWED_ORIGINS="http://localhost:3000,http://localhost:5173" \
  python -m pytest tests/ -q 2>&1
  success "All tests passed"

  # Copy .env for backend
  [ ! -f .env ] && cp ../.env .env

  cd ..

  # ── Frontend setup ─────────────────────────────────────────────────────────
  info "Setting up React frontend…"
  cd frontend

  [ ! -f .env ] && cp .env.example .env
  npm install --silent
  success "Frontend dependencies installed"

  cd ..

  # ── Launch both ───────────────────────────────────────────────────────────
  echo ""
  echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo -e "${GREEN}  ✅  Setup complete — starting servers…${NC}"
  echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo ""
  echo -e "  Frontend: ${CYAN}http://localhost:5173${NC}"
  echo -e "  Backend:  ${CYAN}http://localhost:8000${NC}"
  echo -e "  API Docs: ${CYAN}http://localhost:8000/docs${NC}"
  echo ""
  echo -e "  ${YELLOW}Starting backend in background…${NC}"

  # Start backend
  cd backend
  source venv/bin/activate
  set -o allexport; source ../.env; set +o allexport
  uvicorn main:app --reload --port 8000 &
  BACKEND_PID=$!
  cd ..

  sleep 2

  echo -e "  ${YELLOW}Starting frontend (Ctrl+C to stop both)…${NC}"
  echo ""

  # Start frontend (foreground — Ctrl+C kills both)
  trap "kill $BACKEND_PID 2>/dev/null; echo 'Servers stopped.'" EXIT
  cd frontend
  npm run dev

else
  error "Invalid choice. Run setup.sh again."
fi
