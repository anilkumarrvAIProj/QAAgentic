"""
grounding/engine.py — Grounding Pre-flight Engine

Responsible for:
1. Assembling grounding fields into a structured block
2. Running quality assessment (LLM or heuristic)
3. Locking the grounding context before any agent fires
4. Returning the immutable GroundingContext used by all agents
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

import anthropic
import structlog

from src.config.settings import get_settings
from src.utils.schemas import (
    GroundingInput,
    GroundingPreflightResult,
    GroundingQuality,
    GroundingValidateResponse,
)

log = structlog.get_logger(__name__)

FIELD_MAX   = 1500
TOTAL_MAX   = 6000
MIN_OK_WORDS = 50


@dataclass(frozen=True)
class GroundingContext:
    """
    Immutable grounding context — assembled once during pre-flight,
    locked before any agent fires.  All agents receive the same instance.
    """
    raw:           Optional[str]       # assembled plain-text grounding
    block:         str                 # formatted block for injection into agent prompts
    quality:       GroundingQuality
    token_estimate: int
    fields_loaded: int
    warnings:      tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_empty(self) -> bool:
        return self.raw is None or len(self.raw.strip()) == 0


def _truncate(s: Optional[str], limit: int) -> str:
    return (s or "").strip()[:limit]


def _word_count(s: str) -> int:
    return len(s.split()) if s else 0


def assemble_grounding(inp: GroundingInput) -> tuple[Optional[str], int]:
    """
    Assemble the four grounding fields into a single structured block.
    Returns (assembled_text, fields_loaded_count).
    """
    parts = []
    fields_loaded = 0

    guide   = _truncate(inp.user_guide, FIELD_MAX)
    rules   = _truncate(inp.rules,      FIELD_MAX)
    api     = _truncate(inp.api_schema, FIELD_MAX)
    defects = _truncate(inp.defects,    FIELD_MAX)

    if guide:
        parts.append(f"=== USER GUIDE / PRODUCT DOCUMENTATION ===\n{guide}")
        fields_loaded += 1
    if rules:
        parts.append(f"=== BUSINESS RULES & COMPLIANCE ===\n{rules}")
        fields_loaded += 1
    if api:
        parts.append(f"=== API CONTRACTS & DATA SCHEMA ===\n{api}")
        fields_loaded += 1
    if defects:
        parts.append(f"=== KNOWN DEFECTS & REGRESSION HISTORY ===\n{defects}")
        fields_loaded += 1

    if not parts:
        return None, 0

    assembled = "\n\n".join(parts)[:TOTAL_MAX]
    return assembled, fields_loaded


def assess_quality_heuristic(raw: Optional[str], fields_loaded: int) -> GroundingQuality:
    if not raw:
        return GroundingQuality.EMPTY
    wc = _word_count(raw)
    if wc < MIN_OK_WORDS:
        return GroundingQuality.SPARSE
    if fields_loaded >= 3:
        return GroundingQuality.RICH
    return GroundingQuality.OK


def build_injection_block(raw: Optional[str]) -> str:
    if not raw:
        return ""
    return (
        "\n\n--- LOCKED DOMAIN KNOWLEDGE "
        "(assembled and validated at pre-flight) ---\n"
        f"{raw}\n"
        "--- END DOMAIN KNOWLEDGE ---"
    )


async def run_preflight(inp: GroundingInput) -> tuple[GroundingContext, GroundingPreflightResult]:
    """
    Full pre-flight sequence. Called once at pipeline start.
    Returns the immutable GroundingContext and a status report.
    """
    settings = get_settings()
    warnings: list[str] = []
    checks: dict[str, bool] = {}

    # ── Step 1: Assemble ──────────────────────────────────────────────────
    raw, fields_loaded = assemble_grounding(inp)
    checks["assembled"] = True
    log.info("grounding.assembled", fields=fields_loaded, chars=len(raw) if raw else 0)

    # ── Step 2: Tokenize ──────────────────────────────────────────────────
    wc = _word_count(raw or "")
    token_estimate = round(wc * 1.3)
    checks["tokenized"] = True
    log.info("grounding.tokenized", words=wc, token_estimate=token_estimate)

    # ── Step 3: Quality ───────────────────────────────────────────────────
    quality = assess_quality_heuristic(raw, fields_loaded)
    checks["quality"] = quality not in (GroundingQuality.EMPTY, GroundingQuality.SPARSE)
    if quality == GroundingQuality.EMPTY:
        warnings.append("No grounding provided — agents will produce generic tests.")
    elif quality == GroundingQuality.SPARSE:
        warnings.append(f"Grounding is sparse ({wc} words). Consider adding more domain context.")
    log.info("grounding.quality", quality=quality.value, fields_loaded=fields_loaded)

    # ── Step 4: Build injection block ────────────────────────────────────
    block = build_injection_block(raw)
    checks["injected"] = True

    # ── Step 5: Lock ──────────────────────────────────────────────────────
    checks["locked"] = True
    log.info("grounding.locked", quality=quality.value)

    ctx = GroundingContext(
        raw=raw,
        block=block,
        quality=quality,
        token_estimate=token_estimate,
        fields_loaded=fields_loaded,
        warnings=tuple(warnings),
    )
    result = GroundingPreflightResult(
        assembled=raw is not None,
        quality=quality,
        token_estimate=token_estimate,
        fields_loaded=fields_loaded,
        checks=checks,
        warnings=warnings,
    )
    return ctx, result


async def validate_with_llm(
    inp: GroundingInput,
    model: str,
    client: anthropic.AsyncAnthropic,
) -> GroundingValidateResponse:
    """
    Optional LLM-powered grounding quality assessment.
    Called from the /api/grounding/validate endpoint.
    """
    raw, fields_loaded = assemble_grounding(inp)
    if not raw:
        return GroundingValidateResponse(
            score=0,
            quality=GroundingQuality.EMPTY,
            fields_present=[],
            fields_missing=["user_guide", "rules", "api_schema", "defects"],
            strengths=[],
            gaps=["No grounding context provided"],
            recommendation="Add domain knowledge before running the pipeline.",
            token_estimate=0,
        )

    system = (
        "You are a QA grounding quality assessor. "
        "Evaluate domain context for completeness and testability. "
        "Return ONLY valid JSON (no fences):\n"
        '{"score":0,"quality":"empty|sparse|ok|rich",'
        '"fields_present":[],"fields_missing":[],'
        '"strengths":[],"gaps":[],"recommendation":""}'
    )

    t0 = time.monotonic()
    message = await client.messages.create(
        model=model,
        max_tokens=600,
        system=system,
        messages=[{"role": "user", "content": f"Grounding context:\n{raw}"}],
    )
    elapsed = time.monotonic() - t0
    log.info("grounding.validate.llm", model=model, elapsed_ms=round(elapsed * 1000))

    import json
    text = message.content[0].text if message.content else "{}"
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # heuristic fallback
        quality = assess_quality_heuristic(raw, fields_loaded)
        data = {
            "score": 70 if quality == GroundingQuality.RICH else 50,
            "quality": quality.value,
            "fields_present": [],
            "fields_missing": [],
            "strengths": [],
            "gaps": [],
            "recommendation": "Manual assessment — LLM returned non-JSON.",
        }

    wc = _word_count(raw)
    return GroundingValidateResponse(
        score=data.get("score", 0),
        quality=GroundingQuality(data.get("quality", "sparse")),
        fields_present=data.get("fields_present", []),
        fields_missing=data.get("fields_missing", []),
        strengths=data.get("strengths", []),
        gaps=data.get("gaps", []),
        recommendation=data.get("recommendation", ""),
        token_estimate=round(wc * 1.3),
    )
