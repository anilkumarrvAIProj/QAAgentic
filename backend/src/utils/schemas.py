"""
utils/schemas.py — all Pydantic request/response models
Single source of truth for API contracts.
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, List, Dict, Any
from enum import Enum


# ── Enums ────────────────────────────────────────────────────────────────────

class TestCaseType(str, Enum):
    POSITIVE    = "positive"
    NEGATIVE    = "negative"
    EDGE        = "edge"
    SECURITY    = "security"
    COMPLIANCE  = "compliance"
    REGRESSION  = "regression"

class Priority(str, Enum):
    HIGH    = "high"
    MEDIUM  = "medium"
    LOW     = "low"

class GroundingQuality(str, Enum):
    EMPTY   = "empty"
    SPARSE  = "sparse"
    OK      = "ok"
    RICH    = "rich"

class SecuritySeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH     = "HIGH"
    MEDIUM   = "MEDIUM"
    LOW      = "LOW"
    INFO     = "INFO"


# ── Grounding ─────────────────────────────────────────────────────────────────

class GroundingInput(BaseModel):
    user_guide:  Optional[str] = Field(None, max_length=1500)
    rules:       Optional[str] = Field(None, max_length=1500)
    api_schema:  Optional[str] = Field(None, max_length=1500)
    defects:     Optional[str] = Field(None, max_length=1500)

class GroundingValidateRequest(BaseModel):
    grounding: GroundingInput
    model:     str = "claude-sonnet-4-20250514"

class GroundingFieldStatus(BaseModel):
    loaded:     bool
    word_count: int
    char_count: int

class GroundingValidateResponse(BaseModel):
    score:          int
    quality:        GroundingQuality
    fields_present: List[str]
    fields_missing: List[str]
    strengths:      List[str]
    gaps:           List[str]
    recommendation: str
    token_estimate: int


# ── Pipeline Request ──────────────────────────────────────────────────────────

class AgentModelOverrides(BaseModel):
    master:   Optional[str] = None
    analyser: Optional[str] = None
    testcase: Optional[str] = None
    gherkin:  Optional[str] = None
    data:     Optional[str] = None
    scripts:  Optional[str] = None
    security: Optional[str] = None

class PipelineRequest(BaseModel):
    requirement:     str = Field(..., min_length=20, max_length=2000)
    grounding:       GroundingInput
    framework:       str = Field("Playwright", pattern="^(Playwright|Cypress|Selenium|PyTest|Jest)$")
    fw_structure:    Optional[str] = Field(None, max_length=3000)
    global_model:    str = "claude-sonnet-4-20250514"
    agent_models:    AgentModelOverrides = AgentModelOverrides()

    @field_validator("global_model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        from src.config.models import MODEL_REGISTRY
        if v not in MODEL_REGISTRY:
            raise ValueError(f"Unknown model: {v}")
        return v


# ── Agent Outputs ─────────────────────────────────────────────────────────────

class GroundingPreflightResult(BaseModel):
    assembled:     bool
    quality:       GroundingQuality
    token_estimate: int
    fields_loaded: int
    checks: Dict[str, bool] = Field(default_factory=dict)
    warnings:      List[str] = Field(default_factory=list)

class OrchestrationPlan(BaseModel):
    plan:              str
    grounding_status:  str
    agent_sequence:    str
    security_surface:  str
    compliance_flags:  str
    context_notes:     str
    skip_agents:       str
    raw:               str

class RequirementAnalysis(BaseModel):
    feature:                str = ""
    actors:                 List[str] = []
    preconditions:          List[str] = []
    main_flows:             List[str] = []
    alternative_flows:      List[str] = []
    business_rules:         List[str] = []
    compliance_requirements: List[str] = []
    security_concerns:      List[str] = []
    regression_risks:       List[str] = []
    data_constraints:       List[str] = []

class TestCase(BaseModel):
    id:           str
    title:        str
    type:         TestCaseType
    priority:     Priority
    preconditions: str = ""
    steps:        List[str] = []
    expected:     str = ""
    domain_note:  str = ""
    tags:         List[str] = []

class GherkinScenario(BaseModel):
    title:        str
    test_case_id: str
    feature:      str

class TestDataSet(BaseModel):
    test_case_id: str
    title:        str
    datasets:     List[Dict[str, Any]] = []

class AutomationScript(BaseModel):
    title:        str
    test_case_id: str
    file_path:    str = ""
    code:         str

class SecurityFinding(BaseModel):
    category:        str
    severity:        SecuritySeverity
    owasp_ref:       str = ""
    title:           str
    description:     str
    mitigation_note: str = ""

class SecurityReport(BaseModel):
    summary:  str
    findings: List[SecurityFinding] = []


# ── Agent Run Meta ─────────────────────────────────────────────────────────────

class AgentRunMeta(BaseModel):
    model_config = {"protected_namespaces": ()}

    agent_id:       str
    model_used:     str
    duration_ms:    int
    fallback_used:  bool = False
    error:          Optional[str] = None


# ── Pipeline Response ──────────────────────────────────────────────────────────

class PipelineResponse(BaseModel):
    run_id:           str
    duration_ms:      int
    grounding:        GroundingPreflightResult
    plan:             Optional[OrchestrationPlan] = None
    analysis:         Optional[RequirementAnalysis] = None
    test_cases:       List[TestCase] = []
    gherkin:          List[GherkinScenario] = []
    test_data:        List[TestDataSet] = []
    scripts:          List[AutomationScript] = []
    security:         Optional[SecurityReport] = None
    agent_meta:       List[AgentRunMeta] = []
    warnings:         List[str] = []


# ── Health ─────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    version: str = "4.0.0"
    anthropic_configured: bool
