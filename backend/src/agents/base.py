"""
agents/base.py — Base agent with retry, timeout, fallback, and logging
"""
from __future__ import annotations

import asyncio
import json
import time
from abc import ABC, abstractmethod
from typing import Any, Optional

import anthropic
import structlog

from src.config.models import AGENT_MAX_TOKENS, MODEL_REGISTRY
from src.config.settings import get_settings
from src.utils.schemas import AgentRunMeta

log = structlog.get_logger(__name__)


class AgentError(Exception):
    pass


class BaseAgent(ABC):
    """
    All specialist agents extend this class.
    Handles: model resolution, API call, retry, timeout, fallback, telemetry.
    """

    agent_id: str = "base"

    def __init__(self, client: anthropic.AsyncAnthropic, model_override: Optional[str] = None):
        self.client = client
        settings = get_settings()
        from src.config.models import AGENT_DEFAULT_MODELS
        self.model = model_override or AGENT_DEFAULT_MODELS.get(self.agent_id, settings.default_model)
        self.max_tokens = AGENT_MAX_TOKENS.get(self.agent_id, 1500)
        self.timeout = settings.agent_timeout_seconds
        self.max_retries = settings.agent_max_retries
        self._meta = AgentRunMeta(agent_id=self.agent_id, model_used=self.model, duration_ms=0)

    @abstractmethod
    def build_prompt(self, *args, **kwargs) -> tuple[str, str]:
        """Return (system_prompt, user_prompt)."""
        ...

    @abstractmethod
    def parse_output(self, text: str) -> Any:
        """Parse LLM text output into structured data."""
        ...

    @abstractmethod
    def fallback(self, *args, **kwargs) -> Any:
        """Return hardcoded fallback data if API/parse fails."""
        ...

    async def run(self, *args, **kwargs) -> tuple[Any, AgentRunMeta]:
        system, user = self.build_prompt(*args, **kwargs)
        t0 = time.monotonic()
        text = ""
        error = None
        fallback_used = False

        for attempt in range(self.max_retries + 1):
            if attempt > 0:
                wait = 4 * attempt
                log.warning("agent.retry", agent=self.agent_id, attempt=attempt, wait=wait)
                await asyncio.sleep(wait)
            try:
                text = await self._call(system, user)
                break
            except anthropic.RateLimitError:
                error = "RATE_LIMIT"
                continue
            except anthropic.APIStatusError as e:
                if e.status_code in (500, 529):
                    error = f"API_OVERLOAD_{e.status_code}"
                    continue
                raise AgentError(f"API error {e.status_code}: {e.message}") from e
            except asyncio.TimeoutError:
                error = "TIMEOUT"
                break

        duration_ms = round((time.monotonic() - t0) * 1000)
        log.info("agent.done", agent=self.agent_id, model=self.model,
                 duration_ms=duration_ms, error=error)

        result = None
        if text:
            try:
                result = self.parse_output(text)
            except Exception as e:
                log.warning("agent.parse_failed", agent=self.agent_id, error=str(e))
                error = f"PARSE_ERROR: {e}"

        if result is None:
            result = self.fallback(*args, **kwargs)
            fallback_used = True
            log.warning("agent.fallback_used", agent=self.agent_id)

        meta = AgentRunMeta(
            agent_id=self.agent_id,
            model_used=self.model,
            duration_ms=duration_ms,
            fallback_used=fallback_used,
            error=error,
        )
        return result, meta

    async def _call(self, system: str, user: str) -> str:
        truncated_user = user[:14000]
        async with asyncio.timeout(self.timeout):
            message = await self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": truncated_user}],
            )
        return message.content[0].text if message.content else ""

    @staticmethod
    def _parse_json(text: str) -> Any:
        """Strip markdown fences and parse JSON."""
        cleaned = (
            text.strip()
            .removeprefix("```json").removeprefix("```")
            .removesuffix("```")
            .strip()
        )
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # try to extract first JSON array or object
            import re
            m = re.search(r'(\[[\s\S]*\]|\{[\s\S]*\})', text)
            if m:
                return json.loads(m.group(1))
            raise
