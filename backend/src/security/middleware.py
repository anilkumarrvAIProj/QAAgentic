"""
security/middleware.py — Auth, rate limiting, request logging, CSP headers
"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Dict, Tuple

import structlog
from fastapi import HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

from src.config.settings import get_settings

log = structlog.get_logger(__name__)

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


# ── API Key Auth ───────────────────────────────────────────────────────────────

async def verify_api_key(api_key: str = Security(API_KEY_HEADER)) -> str:
    settings = get_settings()
    if not api_key or api_key != settings.app_api_key:
        log.warning("auth.rejected", key_prefix=api_key[:8] if api_key else "none")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key. Set X-API-Key header.",
        )
    return api_key


# ── In-Memory Rate Limiter (Redis-ready interface) ─────────────────────────────

class InMemoryRateLimiter:
    """
    Simple sliding-window rate limiter.
    In production, replace with Redis-backed implementation via slowapi.
    """

    def __init__(self):
        # { client_ip: [(timestamp, count), ...] }
        self._windows: Dict[str, list] = defaultdict(list)

    def is_allowed(self, client_ip: str, limit: int, window_seconds: int = 60) -> Tuple[bool, int]:
        now = time.time()
        window_start = now - window_seconds
        # clean old entries
        self._windows[client_ip] = [
            t for t in self._windows[client_ip] if t > window_start
        ]
        count = len(self._windows[client_ip])
        if count >= limit:
            return False, limit - count
        self._windows[client_ip].append(now)
        return True, limit - count - 1


_limiter = InMemoryRateLimiter()


async def rate_limit_check(request: Request) -> None:
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    allowed, remaining = _limiter.is_allowed(client_ip, settings.rate_limit_per_minute)
    if not allowed:
        log.warning("rate_limit.exceeded", client_ip=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Max {settings.rate_limit_per_minute} requests/minute.",
            headers={"Retry-After": "60"},
        )


# ── Request Logging Middleware ─────────────────────────────────────────────────

async def log_request(request: Request, call_next):
    t0 = time.monotonic()
    client_ip = request.client.host if request.client else "unknown"

    log.info(
        "request.start",
        method=request.method,
        path=request.url.path,
        client_ip=client_ip,
    )

    response = await call_next(request)
    duration_ms = round((time.monotonic() - t0) * 1000)

    log.info(
        "request.done",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=duration_ms,
    )
    return response


# ── Security Headers Middleware ────────────────────────────────────────────────

async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response
