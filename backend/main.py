"""
main.py — FastAPI application entrypoint
"""
import os
import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from src.config.models import MODEL_REGISTRY
from src.config.settings import get_settings
from src.grounding.engine import validate_with_llm
from src.orchestrator.pipeline import run_pipeline
from src.security.middleware import (
    add_security_headers,
    log_request,
    rate_limit_check,
    verify_api_key,
)
from src.utils.schemas import (
    GroundingValidateRequest,
    HealthResponse,
    PipelineRequest,
    PipelineResponse,
)

import anthropic

# ── Structured logging setup ──────────────────────────────────────────────────

def setup_logging():
    settings = get_settings()
    os.makedirs("logs", exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(message)s",
    )
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


# ── App lifecycle ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    log = structlog.get_logger()
    settings = get_settings()
    log.info("app.startup", env=os.getenv("ENVIRONMENT", "development"))
    yield
    log.info("app.shutdown")


# ── App init ──────────────────────────────────────────────────────────────────

settings = get_settings()

app = FastAPI(
    title="QA Agent Pipeline API",
    description="Enterprise-grade agentic QA automation platform",
    version="4.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── Middleware ────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.middleware("http")(log_request)
app.middleware("http")(add_security_headers)


# ── Global error handler ──────────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    log = structlog.get_logger()
    log.error("unhandled_exception", path=request.url.path, error=str(exc), exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Check server logs."},
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/api/health", response_model=HealthResponse, tags=["System"])
async def health():
    """Health check — no auth required."""
    s = get_settings()
    return HealthResponse(
        status="ok",
        anthropic_configured=bool(s.anthropic_api_key),
    )


@app.get("/api/models", tags=["Config"])
async def list_models(_: str = Depends(verify_api_key)):
    """List all available models from the registry."""
    return {
        "models": [
            {
                "id": m.id,
                "label": m.label,
                "tier": m.tier,
                "max_context": m.max_context,
                "description": m.description,
            }
            for m in MODEL_REGISTRY.values()
        ]
    }


@app.post("/api/grounding/validate", tags=["Grounding"])
async def validate_grounding(
    body: GroundingValidateRequest,
    _: str = Depends(verify_api_key),
    __: None = Depends(rate_limit_check),
):
    """
    LLM-powered grounding quality assessment.
    Run this before the pipeline to score your domain context (0–100).
    """
    s = get_settings()
    client = anthropic.AsyncAnthropic(api_key=s.anthropic_api_key)
    result = await validate_with_llm(body.grounding, body.model, client)
    return result


@app.post("/api/pipeline/run", response_model=PipelineResponse, tags=["Pipeline"])
async def pipeline_run(
    body: PipelineRequest,
    _: str = Depends(verify_api_key),
    __: None = Depends(rate_limit_check),
):
    """
    Run the full QA agent pipeline.

    Phase 0: Grounding pre-flight gate (blocking)
    Phase 1: Master orchestrator
    Phase 2: Requirement analyser
    Phase 3: Test case generation
    Phase 4: Gherkin BDD
    Phase 5: Test data
    Phase 6: Script generation
    Phase 7: Security analysis
    """
    try:
        return await run_pipeline(body)
    except anthropic.AuthenticationError:
        raise HTTPException(status_code=401, detail="Anthropic API key is invalid.")
    except anthropic.PermissionDeniedError:
        raise HTTPException(status_code=403, detail="Anthropic API access denied.")
    except Exception as e:
        log = structlog.get_logger()
        log.error("pipeline.error", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(e)}")
