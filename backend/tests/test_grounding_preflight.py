"""
tests/test_grounding_preflight.py — Deep grounding pre-flight tests
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestGroundingPreflight:
    """
    Tests for the full pre-flight gate sequence.
    Verifies that grounding is assembled, quality-checked, and locked
    BEFORE any agent can access it.
    """

    @pytest.mark.asyncio
    async def test_preflight_returns_locked_context(self):
        from src.grounding.engine import run_preflight
        from src.utils.schemas import GroundingInput, GroundingQuality

        inp = GroundingInput(
            user_guide="Detailed user guide about the login system with multiple flows",
            rules="Accounts lock after 5 failures. GDPR compliance required.",
            api_schema="POST /api/auth/login {email: string, password: string}",
            defects="Bug #881: MFA not shown for admin. Bug #902: Session not cleared."
        )
        ctx, result = await run_preflight(inp)

        # Context must be locked (immutable dataclass)
        assert ctx.raw is not None
        assert ctx.block != ""
        assert "LOCKED DOMAIN KNOWLEDGE" in ctx.block
        assert ctx.fields_loaded == 4
        assert ctx.quality in (GroundingQuality.OK, GroundingQuality.RICH)
        assert result.checks.get("locked") is True
        assert result.checks.get("assembled") is True
        assert result.checks.get("tokenized") is True
        assert result.checks.get("injected") is True

    @pytest.mark.asyncio
    async def test_preflight_empty_grounding_warns(self):
        from src.grounding.engine import run_preflight
        from src.utils.schemas import GroundingInput, GroundingQuality

        ctx, result = await run_preflight(GroundingInput())

        assert ctx.is_empty is True
        assert ctx.quality == GroundingQuality.EMPTY
        assert len(result.warnings) > 0
        assert any("generic" in w.lower() or "grounding" in w.lower() for w in result.warnings)

    @pytest.mark.asyncio
    async def test_preflight_context_is_immutable(self):
        """GroundingContext is frozen — agents cannot mutate it."""
        from src.grounding.engine import run_preflight
        from src.utils.schemas import GroundingInput

        inp = GroundingInput(user_guide="Some guide text for testing immutability")
        ctx, _ = await run_preflight(inp)

        with pytest.raises((AttributeError, TypeError)):
            ctx.raw = "mutated"  # type: ignore

    @pytest.mark.asyncio
    async def test_preflight_sparse_grounding_warns(self):
        from src.grounding.engine import run_preflight
        from src.utils.schemas import GroundingInput, GroundingQuality

        inp = GroundingInput(user_guide="Very short guide")  # < MIN_OK_WORDS
        ctx, result = await run_preflight(inp)

        assert ctx.quality == GroundingQuality.SPARSE
        assert len(result.warnings) > 0

    @pytest.mark.asyncio
    async def test_preflight_block_contains_all_sections(self):
        from src.grounding.engine import run_preflight
        from src.utils.schemas import GroundingInput

        inp = GroundingInput(
            user_guide="Guide content here",
            rules="Rules content here",
            api_schema="API schema here",
            defects="Defect history here"
        )
        ctx, _ = await run_preflight(inp)

        assert "USER GUIDE" in ctx.block
        assert "BUSINESS RULES" in ctx.block
        assert "API CONTRACTS" in ctx.block
        assert "KNOWN DEFECTS" in ctx.block

    @pytest.mark.asyncio
    async def test_preflight_token_estimate_positive(self):
        from src.grounding.engine import run_preflight
        from src.utils.schemas import GroundingInput

        inp = GroundingInput(
            user_guide="word " * 100,
            rules="rule " * 50,
        )
        ctx, result = await run_preflight(inp)

        assert ctx.token_estimate > 0
        assert result.token_estimate > 0


class TestGroundingInjectionBlock:
    """
    Verifies the format of the injection block that agents receive.
    """

    def test_block_has_clear_boundaries(self):
        from src.grounding.engine import build_injection_block
        block = build_injection_block("test context")
        assert block.startswith("\n\n---")
        assert "END DOMAIN KNOWLEDGE" in block

    def test_block_none_returns_empty_string(self):
        from src.grounding.engine import build_injection_block
        assert build_injection_block(None) == ""

    def test_block_empty_string_returns_empty(self):
        from src.grounding.engine import build_injection_block
        assert build_injection_block("") == ""

    def test_block_preserves_content(self):
        from src.grounding.engine import build_injection_block
        content = "IMPORTANT DOMAIN FACT: Users cannot delete their own accounts"
        block = build_injection_block(content)
        assert content in block


class TestAgentModelResolution:
    """
    Verifies per-agent model override logic.
    """

    def test_agent_uses_override_model(self):
        from src.agents.specialists import TestCaseAgent
        agent = TestCaseAgent(MagicMock(), model_override="claude-opus-4-5")
        assert agent.model == "claude-opus-4-5"

    def test_agent_falls_back_to_default(self):
        from src.agents.specialists import GherkinAgent
        from src.config.models import AGENT_DEFAULT_MODELS
        agent = GherkinAgent(MagicMock())
        assert agent.model == AGENT_DEFAULT_MODELS["gherkin"]

    def test_haiku_is_default_for_gherkin(self):
        from src.agents.specialists import GherkinAgent
        agent = GherkinAgent(MagicMock())
        assert "haiku" in agent.model

    def test_haiku_is_default_for_data(self):
        from src.agents.specialists import TestDataAgent
        agent = TestDataAgent(MagicMock())
        assert "haiku" in agent.model

    def test_all_agent_ids_have_defaults(self):
        from src.config.models import AGENT_DEFAULT_MODELS, MODEL_REGISTRY
        for agent_id, model in AGENT_DEFAULT_MODELS.items():
            assert model in MODEL_REGISTRY, f"Agent {agent_id} default model {model} not in registry"


class TestAgentPrompts:
    """
    Verifies agent prompts include critical security/compliance instructions.
    """

    def test_testcase_prompt_requires_security_tests(self):
        from src.agents.specialists import TestCaseAgent
        from src.grounding.engine import GroundingContext
        from src.utils.schemas import GroundingQuality
        agent = TestCaseAgent(MagicMock())
        ctx = GroundingContext(raw=None, block="", quality=GroundingQuality.EMPTY,
                               token_estimate=0, fields_loaded=0)
        analysis = MagicMock()
        analysis.model_dump.return_value = {}
        sys_prompt, _ = agent.build_prompt("test req", analysis, ctx)
        assert "security" in sys_prompt.lower()
        assert "compliance" in sys_prompt.lower()
        assert "MANDATORY" in sys_prompt

    def test_script_prompt_includes_framework(self):
        from src.agents.specialists import ScriptAgent
        from src.grounding.engine import GroundingContext
        from src.utils.schemas import GroundingQuality
        agent = ScriptAgent(MagicMock())
        ctx = GroundingContext(raw=None, block="", quality=GroundingQuality.EMPTY,
                               token_estimate=0, fields_loaded=0)
        sys_prompt, user_prompt = agent.build_prompt([], "Playwright", "tests/", ctx)
        assert "Playwright" in sys_prompt
        assert "PROJECT STRUCTURE" in user_prompt
        assert "Page Object" in sys_prompt

    def test_security_prompt_references_owasp(self):
        from src.agents.specialists import SecurityAgent
        from src.grounding.engine import GroundingContext
        from src.utils.schemas import GroundingQuality
        agent = SecurityAgent(MagicMock())
        ctx = GroundingContext(raw=None, block="", quality=GroundingQuality.EMPTY,
                               token_estimate=0, fields_loaded=0)
        sys_prompt, _ = agent.build_prompt("req", [], ctx)
        assert "OWASP" in sys_prompt

    def test_master_prompt_lists_all_agents(self):
        from src.agents.specialists import MasterAgent
        from src.grounding.engine import GroundingContext
        from src.utils.schemas import GroundingQuality
        agent = MasterAgent(MagicMock())
        ctx = GroundingContext(raw=None, block="", quality=GroundingQuality.EMPTY,
                               token_estimate=0, fields_loaded=0)
        sys_prompt, user_prompt = agent.build_prompt("req", ctx)
        # Verify critical orchestration instructions are present
        assert "ORCHESTRATION_PLAN" in sys_prompt
        assert "AGENT_SEQUENCE" in sys_prompt
        assert "SECURITY_SURFACE" in sys_prompt
        assert "COMPLIANCE_FLAGS" in sys_prompt
        assert "SKIP_AGENTS" in sys_prompt
        assert "GROUNDING_STATUS" in sys_prompt
        # Verify requirement is injected into user prompt
        assert "req" in user_prompt


from unittest.mock import MagicMock
