.PHONY: help setup up down logs test lint clean shell-backend shell-frontend

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ── Docker commands ──────────────────────────────────────────────────────────

up: ## Start all services with Docker Compose
	docker-compose up --build -d
	@echo ""
	@echo "  App:      http://localhost:3000"
	@echo "  API Docs: http://localhost:8000/docs"

down: ## Stop all services
	docker-compose down

logs: ## Tail logs for all services
	docker-compose logs -f

logs-backend: ## Tail backend logs only
	docker-compose logs -f backend

restart: ## Restart all services
	docker-compose restart

# ── Local dev commands ────────────────────────────────────────────────────────

venv: ## Create backend virtual environment
	cd backend && python3 -m venv venv
	cd backend && venv/bin/pip install --upgrade pip -q
	cd backend && venv/bin/pip install -r requirements.txt -q
	@echo "  Activate: source backend/venv/bin/activate"

backend: ## Start backend locally (hot reload)
	cd backend && \
	  set -o allexport && source ../.env && set +o allexport && \
	  venv/bin/uvicorn main:app --reload --port 8000

frontend: ## Start frontend locally (hot reload)
	cd frontend && npm install --silent && npm run dev

# ── Testing ──────────────────────────────────────────────────────────────────

test: ## Run all backend tests
	cd backend && \
	  ANTHROPIC_API_KEY=$$(grep ANTHROPIC_API_KEY ../.env | cut -d= -f2-) \
	  APP_SECRET_KEY=$$(grep APP_SECRET_KEY ../.env | cut -d= -f2- || echo "test-secret") \
	  APP_API_KEY=$$(grep APP_API_KEY ../.env | cut -d= -f2- || echo "dev-api-key") \
	  ALLOWED_ORIGINS="http://localhost:3000" \
	  venv/bin/python -m pytest tests/ -v

test-ci: ## Run tests in CI mode (no venv assumed, uses system Python)
	cd backend && \
	  ANTHROPIC_API_KEY=sk-ant-test-key-1234567890 \
	  APP_SECRET_KEY=test-secret-key-minimum-32-chars \
	  APP_API_KEY=dev-api-key \
	  ALLOWED_ORIGINS=http://localhost:3000 \
	  python -m pytest tests/ -v

test-docker: ## Run tests inside Docker container
	docker-compose run --rm backend python -m pytest tests/ -v

# ── Code quality ─────────────────────────────────────────────────────────────

lint: ## Lint backend (ruff) and frontend (eslint)
	cd backend && venv/bin/python -m ruff check src/ main.py || true
	cd frontend && npm run lint || true

typecheck: ## TypeScript type check
	cd frontend && npm run type-check

# ── Utilities ─────────────────────────────────────────────────────────────────

clean: ## Remove build artefacts and caches
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	rm -rf frontend/dist frontend/node_modules/.vite 2>/dev/null || true
	@echo "Clean complete"

shell-backend: ## Open shell in running backend container
	docker-compose exec backend /bin/bash

shell-frontend: ## Open shell in running frontend container
	docker-compose exec frontend /bin/sh

env-check: ## Validate .env is correctly configured
	@if [ ! -f .env ]; then echo "ERROR: .env not found. Run: cp .env.example .env"; exit 1; fi
	@if grep -q "your-key-here" .env; then echo "ERROR: Edit .env — ANTHROPIC_API_KEY is still placeholder"; exit 1; fi
	@echo "  .env looks good"
