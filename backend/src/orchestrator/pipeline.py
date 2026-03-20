"""
orchestrator/pipeline.py — Master pipeline runner
Coordinates: grounding pre-flight → master agent → specialist agents in sequence
"""
from __future__ import annotations

import time
import uuid
from typing import Optional

import anthropic
import structlog

from src.agents.specialists import (
    AnalyserAgent, GherkinAgent, MasterAgent,
    ScriptAgent, SecurityAgent, TestCaseAgent, TestDataAgent,
)
from src.config.settings import get_settings
from src.grounding.engine import run_preflight
from src.utils.schemas import (
    AgentModelOverrides, PipelineRequest, PipelineResponse,
)

log = structlog.get_logger(__name__)


async def run_pipeline(request: PipelineRequest) -> PipelineResponse:
    """
    Full pipeline execution.

    Phase 0: Grounding pre-flight (blocking gate)
    Phase 1: Master orchestrator
    Phase 2: Requirement analyser
    Phase 3: Test case generation
    Phase 4: Gherkin BDD conversion
    Phase 5: Test data generation
    Phase 6: Script generation
    Phase 7: Security analysis
    """
    settings = get_settings()
    run_id = str(uuid.uuid4())
    t0 = time.monotonic()
    agent_meta = []
    warnings: list[str] = []

    log.info("pipeline.start", run_id=run_id, framework=request.framework)

    # Build Anthropic client — API key stays server-side
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    def model_for(agent_id: str) -> Optional[str]:
        """Resolve per-agent model override or fall back to global."""
        override = getattr(request.agent_models, agent_id, None)
        return override or request.global_model or None

    # ══════════════════════════════════════════════════════
    #  PHASE 0 — GROUNDING PRE-FLIGHT (BLOCKING GATE)
    #  No agent fires until grounding is locked.
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=0, name="grounding_preflight")
    grounding_ctx, grounding_result = await run_preflight(request.grounding)
    warnings.extend(grounding_result.warnings)

    log.info("pipeline.grounding_locked",
             quality=grounding_ctx.quality.value,
             token_estimate=grounding_ctx.token_estimate,
             fields=grounding_ctx.fields_loaded)

    req = request.requirement

    # ══════════════════════════════════════════════════════
    #  PHASE 1 — MASTER AGENT
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=1, name="master_agent")
    master = MasterAgent(client, model_for("master"))
    plan, meta = await master.run(req, grounding_ctx)
    agent_meta.append(meta)

    # ══════════════════════════════════════════════════════
    #  PHASE 2 — REQUIREMENT ANALYSER
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=2, name="analyser")
    analyser = AnalyserAgent(client, model_for("analyser"))
    analysis, meta = await analyser.run(req, plan.raw, grounding_ctx)
    agent_meta.append(meta)

    # ══════════════════════════════════════════════════════
    #  PHASE 3 — TEST CASE GENERATION
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=3, name="testcase")
    tc_agent = TestCaseAgent(client, model_for("testcase"))
    test_cases, meta = await tc_agent.run(req, analysis, grounding_ctx)
    agent_meta.append(meta)

    # ══════════════════════════════════════════════════════
    #  PHASE 4 — GHERKIN BDD
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=4, name="gherkin")
    gh_agent = GherkinAgent(client, model_for("gherkin"))
    gherkin, meta = await gh_agent.run(req, test_cases, grounding_ctx)
    agent_meta.append(meta)

    # ══════════════════════════════════════════════════════
    #  PHASE 5 — TEST DATA
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=5, name="test_data")
    data_agent = TestDataAgent(client, model_for("data"))
    test_data, meta = await data_agent.run(test_cases, grounding_ctx)
    agent_meta.append(meta)

    # ══════════════════════════════════════════════════════
    #  PHASE 6 — SCRIPT GENERATION
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=6, name="scripts")
    script_agent = ScriptAgent(client, model_for("scripts"))
    scripts, meta = await script_agent.run(
        test_cases, request.framework, request.fw_structure, grounding_ctx
    )
    agent_meta.append(meta)

    # ══════════════════════════════════════════════════════
    #  PHASE 7 — SECURITY ANALYSIS
    # ══════════════════════════════════════════════════════
    log.info("pipeline.phase", phase=7, name="security")
    sec_agent = SecurityAgent(client, model_for("security"))
    security, meta = await sec_agent.run(req, test_cases, grounding_ctx)
    agent_meta.append(meta)

    # ══════════════════════════════════════════════════════
    #  DONE
    # ══════════════════════════════════════════════════════
    duration_ms = round((time.monotonic() - t0) * 1000)
    fallback_count = sum(1 for m in agent_meta if m.fallback_used)
    log.info("pipeline.complete", run_id=run_id, duration_ms=duration_ms,
             tests=len(test_cases), fallbacks=fallback_count)

    return PipelineResponse(
        run_id=run_id,
        duration_ms=duration_ms,
        grounding=grounding_result,
        plan=plan,
        analysis=analysis,
        test_cases=test_cases,
        gherkin=gherkin,
        test_data=test_data,
        scripts=scripts,
        security=security,
        agent_meta=agent_meta,
        warnings=warnings,
    )
