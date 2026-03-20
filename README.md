# QA Agent Pipeline — Enterprise Edition

A production-grade, full-stack agentic QA automation platform built with:

- **Backend**: FastAPI (Python) — API key secured server-side, agent orchestration, grounding engine
- **Frontend**: React + TypeScript + Vite — enterprise UI
- **Auth**: API-key-based auth with rate limiting and request logging
- **Infra**: Docker Compose (app + Redis for rate limiting/session)

## Architecture

```
qa-pipeline/
├── backend/                  # FastAPI Python backend
│   ├── src/
│   │   ├── agents/           # Specialist agent implementations
│   │   ├── grounding/        # Pre-flight grounding engine
│   │   ├── orchestrator/     # Master agent + pipeline runner
│   │   ├── security/         # Auth middleware, rate limiting
│   │   ├── config/           # Settings, model registry
│   │   ├── middleware/        # Request logging, error handling
│   │   └── utils/            # Helpers
│   ├── tests/                # Pytest test suite
│   ├── main.py               # FastAPI entrypoint
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                 # React + TypeScript + Vite
│   ├── src/
│   │   ├── components/       # UI components
│   │   ├── pages/            # Route pages
│   │   ├── hooks/            # Custom React hooks
│   │   ├── store/            # Zustand state management
│   │   ├── api/              # API client (Axios)
│   │   └── types/            # TypeScript interfaces
│   ├── package.json
│   ├── vite.config.ts
│   └── Dockerfile
├── docker/
│   └── nginx.conf            # Reverse proxy config
├── docker-compose.yml        # Full stack orchestration
├── .env.example              # Environment variable template
└── README.md
```

## Quick Start

### Prerequisites
- Docker Desktop (recommended) OR Python 3.11+ and Node.js 18+
- Anthropic API key

### 1. Clone and configure
```bash
git clone <your-repo>
cd qa-pipeline
cp .env.example .env
# Edit .env — add your ANTHROPIC_API_KEY
```

### 2. Run with Docker (recommended)
```bash
docker-compose up --build
# App: http://localhost:3000
# API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### 3. Run without Docker

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

## Environment Variables

| Variable | Description | Required |
|---|---|---|
| `ANTHROPIC_API_KEY` | Your Anthropic API key | Yes |
| `APP_SECRET_KEY` | JWT signing secret (generate a random string) | Yes |
| `ALLOWED_ORIGINS` | CORS origins (comma-separated) | Yes |
| `REDIS_URL` | Redis connection string for rate limiting | No (defaults to in-memory) |
| `LOG_LEVEL` | Logging level (INFO/DEBUG/WARNING) | No |
| `RATE_LIMIT_PER_MINUTE` | Requests per minute per client | No (default: 10) |

## Security

- API key stored server-side in `.env` — never exposed to browser
- All requests authenticated via `X-API-Key` header (configurable)
- Rate limiting per client IP (Redis-backed or in-memory)
- Input sanitisation and length enforcement on all endpoints
- CORS restricted to configured origins
- CSP headers on all responses
- Request/response audit logging
- No user data persisted — stateless pipeline runs

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/pipeline/run` | Run full agent pipeline |
| `POST` | `/api/grounding/validate` | Pre-validate grounding quality |
| `GET`  | `/api/models` | List available models |
| `GET`  | `/api/health` | Health check |
| `GET`  | `/docs` | Swagger UI |
