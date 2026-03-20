"""
tests/test_pipeline.py — Integration and unit tests
Run with: pytest tests/ -v
"""
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def anyio_backend():
    return "asyncio"

@pytest.fixture
def valid_request_body():
    return {
        "requirement": "As a user I want to log in with email and password so I can access my account",
        "grounding": {
            "user_guide": "Users log in via /login with email and password fields",
            "rules": "Accounts lock after 5 failed attempts. PCI DSS 8.2 compliance required.",
            "api_schema": "POST /api/auth/login {email: string, password: string} → {token: string, expires: int}",
            "defects": "Bug #881: MFA not shown for admin accounts. Fixed in v2.3."
        },
        "framework": "Playwright",
        "fw_structure": "tests/\n  e2e/\n    auth/\n      login.spec.ts\n  pages/\n    LoginPage.ts",
        "global_model": "claude-sonnet-4-20250514",
        "agent_models": {}
    }

@pytest.fixture
def api_headers():
    return {"X-API-Key": "dev-api-key"}


# ── Grounding Engine Tests ─────────────────────────────────────────────────────

class TestGroundingEngine:

    def test_assemble_grounding_all_fields(self):
        from src.grounding.engine import assemble_grounding
        from src.utils.schemas import GroundingInput
        inp = GroundingInput(
            user_guide="User guide text",
            rules="Business rules",
            api_schema="API schema",
            defects="Known defects"
        )
        raw, fields = assemble_grounding(inp)
        assert raw is not None
        assert fields == 4
        assert "USER GUIDE" in raw
        assert "BUSINESS RULES" in raw
        assert "API CONTRACTS" in raw
        assert "KNOWN DEFECTS" in raw

    def test_assemble_grounding_empty(self):
        from src.grounding.engine import assemble_grounding
        from src.utils.schemas import GroundingInput
        inp = GroundingInput()
        raw, fields = assemble_grounding(inp)
        assert raw is None
        assert fields == 0

    def test_assemble_grounding_respects_field_limit(self):
        """
        Pydantic enforces max_length=1500 at the schema level (correct behaviour).
        This test verifies the engine's _truncate helper works independently.
        """
        from src.grounding.engine import _truncate, FIELD_MAX
        long_text = "word " * 1000  # ~5000 chars, way over 1500
        result = _truncate(long_text, FIELD_MAX)
        assert len(result) <= FIELD_MAX

    def test_quality_heuristic_empty(self):
        from src.grounding.engine import assess_quality_heuristic
        from src.utils.schemas import GroundingQuality
        assert assess_quality_heuristic(None, 0) == GroundingQuality.EMPTY

    def test_quality_heuristic_sparse(self):
        from src.grounding.engine import assess_quality_heuristic
        from src.utils.schemas import GroundingQuality
        assert assess_quality_heuristic("a few words only", 1) == GroundingQuality.SPARSE

    def test_quality_heuristic_rich(self):
        from src.grounding.engine import assess_quality_heuristic
        from src.utils.schemas import GroundingQuality
        text = " ".join(["word"] * 200)
        assert assess_quality_heuristic(text, 4) == GroundingQuality.RICH

    def test_build_injection_block_format(self):
        from src.grounding.engine import build_injection_block
        block = build_injection_block("some context")
        assert "LOCKED DOMAIN KNOWLEDGE" in block
        assert "some context" in block
        assert "END DOMAIN KNOWLEDGE" in block

    def test_build_injection_block_empty(self):
        from src.grounding.engine import build_injection_block
        assert build_injection_block(None) == ""
        assert build_injection_block("") == ""


# ── Schema Validation Tests ────────────────────────────────────────────────────

class TestSchemas:

    def test_pipeline_request_validates_model(self):
        from src.utils.schemas import PipelineRequest, GroundingInput
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            PipelineRequest(
                requirement="A" * 25,
                grounding=GroundingInput(),
                global_model="invalid-model-xyz",
            )

    def test_pipeline_request_validates_requirement_min_length(self):
        from src.utils.schemas import PipelineRequest, GroundingInput
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            PipelineRequest(
                requirement="too short",
                grounding=GroundingInput(),
            )

    def test_pipeline_request_validates_framework(self):
        from src.utils.schemas import PipelineRequest, GroundingInput
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            PipelineRequest(
                requirement="A" * 25,
                grounding=GroundingInput(),
                framework="InvalidFW",
            )

    def test_valid_pipeline_request(self):
        from src.utils.schemas import PipelineRequest, GroundingInput
        req = PipelineRequest(
            requirement="As a user I want to log in with email and password",
            grounding=GroundingInput(user_guide="Login page docs"),
            framework="Playwright",
        )
        assert req.framework == "Playwright"


# ── API Endpoint Tests ─────────────────────────────────────────────────────────

class TestHealthEndpoint:

    @pytest.mark.anyio
    async def test_health_returns_ok(self):
        with patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "sk-ant-test-key-1234567890",
            "APP_SECRET_KEY": "test-secret-key",
            "APP_API_KEY": "dev-api-key",
            "ALLOWED_ORIGINS": "http://localhost:3000",
        }):
            from main import app
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.get("/api/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"


class TestAuthMiddleware:

    @pytest.mark.anyio
    async def test_missing_api_key_returns_401(self):
        with patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "sk-ant-test-key-1234567890",
            "APP_SECRET_KEY": "test-secret-key",
            "APP_API_KEY": "dev-api-key",
            "ALLOWED_ORIGINS": "http://localhost:3000",
        }):
            from main import app
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.get("/api/models")
            assert resp.status_code == 401

    @pytest.mark.anyio
    async def test_wrong_api_key_returns_401(self):
        with patch.dict(os.environ, {
            "ANTHROPIC_API_KEY": "sk-ant-test-key-1234567890",
            "APP_SECRET_KEY": "test-secret-key",
            "APP_API_KEY": "dev-api-key",
            "ALLOWED_ORIGINS": "http://localhost:3000",
        }):
            from main import app
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.get("/api/models", headers={"X-API-Key": "wrong-key"})
            assert resp.status_code == 401


# ── Agent Unit Tests ───────────────────────────────────────────────────────────

class TestAgentFallbacks:

    def test_testcase_agent_fallback_returns_list(self):
        from src.agents.specialists import TestCaseAgent
        from unittest.mock import MagicMock
        agent = TestCaseAgent(MagicMock())
        result = agent.fallback()
        assert isinstance(result, list)
        assert len(result) >= 5
        # must include security and compliance types
        types = {tc.type.value for tc in result}
        assert "security" in types
        assert "compliance" in types or "regression" in types

    def test_security_agent_fallback_has_findings(self):
        from src.agents.specialists import SecurityAgent
        agent = SecurityAgent(MagicMock())
        result = agent.fallback()
        assert result.findings
        severities = {f.severity.value for f in result.findings}
        assert "CRITICAL" in severities or "HIGH" in severities

    def test_master_agent_fallback_has_plan(self):
        from src.agents.specialists import MasterAgent
        from src.grounding.engine import GroundingContext
        from src.utils.schemas import GroundingQuality
        agent = MasterAgent(MagicMock())
        ctx = GroundingContext(raw=None, block="", quality=GroundingQuality.EMPTY,
                               token_estimate=0, fields_loaded=0)
        result = agent.fallback("test req", ctx)
        assert result.plan
        assert result.agent_sequence

    def test_agent_parse_json_strips_fences(self):
        from src.agents.base import BaseAgent
        raw = '```json\n[{"id":"TC001"}]\n```'
        result = BaseAgent._parse_json(raw)
        assert result == [{"id": "TC001"}]

    def test_agent_parse_json_extracts_embedded(self):
        from src.agents.base import BaseAgent
        raw = 'Here is the result:\n[{"id":"TC001","title":"Test"}]\nEnd.'
        result = BaseAgent._parse_json(raw)
        assert result[0]["id"] == "TC001"
