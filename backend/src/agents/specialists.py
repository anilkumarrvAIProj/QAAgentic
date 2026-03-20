"""
agents/specialists.py — All specialist agent implementations
Each agent: MasterAgent, AnalyserAgent, TestCaseAgent, GherkinAgent,
            TestDataAgent, ScriptAgent, SecurityAgent
"""
from __future__ import annotations

from typing import Any, List, Optional

from src.agents.base import BaseAgent
from src.grounding.engine import GroundingContext
from src.utils.schemas import (
    AutomationScript, GherkinScenario, OrchestrationPlan,
    RequirementAnalysis, SecurityFinding, SecurityReport,
    TestCase, TestCaseType, TestDataSet, Priority, SecuritySeverity,
)


# ── Master Orchestrator ────────────────────────────────────────────────────────

class MasterAgent(BaseAgent):
    agent_id = "master"

    def build_prompt(self, req: str, grounding: GroundingContext) -> tuple[str, str]:
        system = (
            "You are the Master Orchestration Agent for a QA automation pipeline.\n"
            "You receive a requirement and LOCKED domain grounding context (pre-validated).\n"
            "Plan the specialist agent pipeline.\n"
            "Return EXACTLY (plain text, no markdown):\n"
            "ORCHESTRATION_PLAN: <one-line summary>\n"
            "GROUNDING_STATUS: <what domain knowledge is available per agent>\n"
            "AGENT_SEQUENCE: <ordered agents with focus per agent>\n"
            "SECURITY_SURFACE: <OWASP risks in this requirement>\n"
            "COMPLIANCE_FLAGS: <GDPR/PCI/HIPAA/ISO concerns>\n"
            "CONTEXT_NOTES: <facts all agents must know>\n"
            "SKIP_AGENTS: <agents to skip or NONE>"
        )
        user = f"Requirement:\n{req}{grounding.block}"
        return system, user

    def parse_output(self, text: str) -> OrchestrationPlan:
        lines = {
            k.strip(): v.strip()
            for line in text.splitlines()
            if ":" in line
            for k, v in [line.split(":", 1)]
        }
        return OrchestrationPlan(
            plan=lines.get("ORCHESTRATION_PLAN", ""),
            grounding_status=lines.get("GROUNDING_STATUS", ""),
            agent_sequence=lines.get("AGENT_SEQUENCE", ""),
            security_surface=lines.get("SECURITY_SURFACE", ""),
            compliance_flags=lines.get("COMPLIANCE_FLAGS", ""),
            context_notes=lines.get("CONTEXT_NOTES", ""),
            skip_agents=lines.get("SKIP_AGENTS", "NONE"),
            raw=text,
        )

    def fallback(self, req: str, grounding: GroundingContext) -> OrchestrationPlan:
        return OrchestrationPlan(
            plan="Default pipeline — all specialist agents will run in sequence.",
            grounding_status=f"Grounding quality: {grounding.quality.value}",
            agent_sequence="Analyser → TestCase → Gherkin → Data → Scripts → Security",
            security_surface="Authentication, input validation, session management",
            compliance_flags="Assess based on requirement content",
            context_notes="Use domain grounding where available",
            skip_agents="NONE",
            raw="",
        )


# ── Requirement Analyser ───────────────────────────────────────────────────────

class AnalyserAgent(BaseAgent):
    agent_id = "analyser"

    def build_prompt(self, req: str, plan: str, grounding: GroundingContext) -> tuple[str, str]:
        system = (
            "You are a senior business analyst. Extract all testable aspects.\n"
            "Return ONLY valid JSON (no fences):\n"
            '{"feature":"","actors":[],"preconditions":[],"mainFlows":[],'
            '"alternativeFlows":[],"businessRules":[],"complianceRequirements":[],'
            '"securityConcerns":[],"regressionRisks":[],"dataConstraints":[]}'
        )
        user = f"Requirement:\n{req}\n\nOrchestration Plan:\n{plan}{grounding.block}"
        return system, user

    def parse_output(self, text: str) -> RequirementAnalysis:
        d = self._parse_json(text)
        return RequirementAnalysis(
            feature=d.get("feature", ""),
            actors=d.get("actors", []),
            preconditions=d.get("preconditions", []),
            main_flows=d.get("mainFlows", []),
            alternative_flows=d.get("alternativeFlows", []),
            business_rules=d.get("businessRules", []),
            compliance_requirements=d.get("complianceRequirements", []),
            security_concerns=d.get("securityConcerns", []),
            regression_risks=d.get("regressionRisks", []),
            data_constraints=d.get("dataConstraints", []),
        )

    def fallback(self, *args, **kwargs) -> RequirementAnalysis:
        return RequirementAnalysis(feature="Feature extracted from requirement")


# ── Test Case Agent ────────────────────────────────────────────────────────────

class TestCaseAgent(BaseAgent):
    agent_id = "testcase"

    def build_prompt(
        self, req: str, analysis: RequirementAnalysis, grounding: GroundingContext
    ) -> tuple[str, str]:
        import json
        system = (
            "You are a senior QA engineer. Generate grounded test cases.\n"
            "MANDATORY: ≥2 security tests, ≥1 compliance test, ≥1 regression test.\n"
            "Return ONLY valid JSON array (no fences):\n"
            '[{"id":"TC001","title":"","type":"positive|negative|edge|security|compliance|regression",'
            '"priority":"high|medium|low","preconditions":"","steps":[""],'
            '"expected":"","domainNote":"why this matters per domain context","tags":[""]}]\n'
            "Generate 10-12 tests. Reference domain knowledge in domainNote."
        )
        user = (
            f"Requirement:\n{req}\n\n"
            f"Analysis:\n{json.dumps(analysis.model_dump())}"
            f"{grounding.block}"
        )
        return system, user

    def parse_output(self, text: str) -> List[TestCase]:
        items = self._parse_json(text)
        result = []
        for i in items:
            try:
                result.append(TestCase(
                    id=i.get("id", f"TC{len(result)+1:03d}"),
                    title=i.get("title", ""),
                    type=TestCaseType(i.get("type", "positive")),
                    priority=Priority(i.get("priority", "medium")),
                    preconditions=i.get("preconditions", ""),
                    steps=i.get("steps", []),
                    expected=i.get("expected", ""),
                    domain_note=i.get("domainNote", ""),
                    tags=i.get("tags", []),
                ))
            except Exception:
                continue
        return result if result else self.fallback()

    def fallback(self, *args, **kwargs) -> List[TestCase]:
        return [
            TestCase(id="TC001", title="Valid login with correct credentials",
                     type=TestCaseType.POSITIVE, priority=Priority.HIGH,
                     preconditions="User is registered", steps=["Navigate to /login","Enter valid credentials","Submit"],
                     expected="Redirected to dashboard", domain_note="Core happy path", tags=["auth","smoke"]),
            TestCase(id="TC002", title="Login fails with wrong password",
                     type=TestCaseType.NEGATIVE, priority=Priority.HIGH,
                     preconditions="User is registered", steps=["Enter valid email, wrong password","Submit"],
                     expected="Generic error shown", domain_note="Credential validation", tags=["auth"]),
            TestCase(id="TC003", title="Account lockout after 5 failures",
                     type=TestCaseType.SECURITY, priority=Priority.HIGH,
                     preconditions="User is registered", steps=["Fail login 5 times consecutively"],
                     expected="Account locked, notification sent", domain_note="OWASP A07 brute-force", tags=["security","owasp"]),
            TestCase(id="TC004", title="SQL injection in login fields",
                     type=TestCaseType.SECURITY, priority=Priority.HIGH,
                     preconditions="Login page accessible", steps=["Enter SQL injection in email field","Submit"],
                     expected="Input sanitised, 401 returned", domain_note="OWASP A03 Injection", tags=["security","owasp"]),
            TestCase(id="TC005", title="Password field never in plaintext",
                     type=TestCaseType.COMPLIANCE, priority=Priority.MEDIUM,
                     preconditions="Login page loaded", steps=["Inspect DOM of password field"],
                     expected="type=password always set", domain_note="PCI DSS 8.2", tags=["compliance","pci"]),
            TestCase(id="TC006", title="MFA prompt for high-privilege accounts",
                     type=TestCaseType.REGRESSION, priority=Priority.HIGH,
                     preconditions="MFA-enabled account", steps=["Login with valid credentials"],
                     expected="MFA challenge before dashboard", domain_note="Regression bug #881", tags=["auth","mfa","regression"]),
        ]


# ── Gherkin Agent ──────────────────────────────────────────────────────────────

class GherkinAgent(BaseAgent):
    agent_id = "gherkin"

    def build_prompt(
        self, req: str, test_cases: List[TestCase], grounding: GroundingContext
    ) -> tuple[str, str]:
        import json
        system = (
            "You are a BDD expert. Convert test cases to Gherkin using domain terminology.\n"
            "Return ONLY valid JSON array (no fences):\n"
            '[{"title":"","testCaseId":"TC001",'
            '"feature":"Feature: ...\\n\\n  @tag\\n  Scenario: ...\\n    Given ...\\n    When ...\\n    Then ..."}]'
        )
        user = (
            f"Requirement:\n{req}\n\n"
            f"Test Cases:\n{json.dumps([tc.model_dump() for tc in test_cases])}"
            f"{grounding.block}"
        )
        return system, user

    def parse_output(self, text: str) -> List[GherkinScenario]:
        items = self._parse_json(text)
        return [
            GherkinScenario(
                title=i.get("title", ""),
                test_case_id=i.get("testCaseId", ""),
                feature=i.get("feature", ""),
            )
            for i in items
        ]

    def fallback(self, req: str, test_cases: List[TestCase], grounding: GroundingContext) -> List[GherkinScenario]:
        return [
            GherkinScenario(
                title=tc.title,
                test_case_id=tc.id,
                feature=(
                    f"Feature: {tc.title}\n\n"
                    f"  @{' @'.join(tc.tags) if tc.tags else 'test'}\n"
                    f"  Scenario: {tc.title}\n"
                    f"    Given {tc.preconditions or 'the system is ready'}\n"
                    f"    When the user performs the required action\n"
                    f"    Then {tc.expected or 'the expected result is observed'}"
                )
            )
            for tc in test_cases[:6]
        ]


# ── Test Data Agent ────────────────────────────────────────────────────────────

class TestDataAgent(BaseAgent):
    agent_id = "data"

    def build_prompt(self, test_cases: List[TestCase], grounding: GroundingContext) -> tuple[str, str]:
        import json
        system = (
            "You are a test data architect. Generate schema-accurate, boundary-correct datasets.\n"
            "Return ONLY valid JSON array (no fences):\n"
            '[{"testCaseId":"TC001","title":"",'
            '"datasets":[{"scenario":"valid|invalid|boundary|null","notes":"","[field]":"[value]"}]}]\n'
            "3 datasets per test case. Use EXACT field names from API schema in grounding."
        )
        user = (
            f"Test Cases:\n{json.dumps([tc.model_dump() for tc in test_cases[:8]])}"
            f"{grounding.block}"
        )
        return system, user

    def parse_output(self, text: str) -> List[TestDataSet]:
        items = self._parse_json(text)
        return [
            TestDataSet(
                test_case_id=i.get("testCaseId", ""),
                title=i.get("title", ""),
                datasets=i.get("datasets", []),
            )
            for i in items
        ]

    def fallback(self, test_cases: List[TestCase], grounding: GroundingContext) -> List[TestDataSet]:
        return [
            TestDataSet(
                test_case_id=tc.id,
                title=tc.title,
                datasets=[
                    {"scenario": "valid",    "email": "user@corp.com", "password": "Secure!123", "expectedStatus": 200, "notes": "Positive path"},
                    {"scenario": "invalid",  "email": "user@corp.com", "password": "wrong",       "expectedStatus": 401, "notes": "Negative path"},
                    {"scenario": "boundary", "email": "a@b.co",        "password": "P@1",         "expectedStatus": 422, "notes": "Min-length boundary"},
                ]
            )
            for tc in test_cases[:5]
        ]


# ── Script Generator ───────────────────────────────────────────────────────────

class ScriptAgent(BaseAgent):
    agent_id = "scripts"

    def build_prompt(
        self,
        test_cases: List[TestCase],
        framework: str,
        fw_structure: Optional[str],
        grounding: GroundingContext,
    ) -> tuple[str, str]:
        import json
        system = (
            f"You are a test automation architect expert in {framework}.\n"
            "You MUST align generated scripts to the PROJECT STRUCTURE provided — "
            "use exact file paths, import patterns, and naming conventions shown.\n"
            "Use real API endpoints and response codes from grounding.\n"
            "Apply Page Object pattern. Full assertions. Production-ready.\n"
            "Return ONLY valid JSON array (no fences):\n"
            '[{"title":"","testCaseId":"TC001","filePath":"tests/e2e/auth/login.spec.ts",'
            '"code":"complete runnable code matching project structure"}]\n'
            "Generate 3 complete scripts."
        )
        struct_section = fw_structure or "(not provided — use framework defaults)"
        user = (
            f"Framework: {framework}\n\n"
            f"PROJECT STRUCTURE (align imports and file paths to this):\n{struct_section}\n\n"
            f"Test Cases:\n{json.dumps([tc.model_dump() for tc in test_cases[:5]])}"
            f"{grounding.block}"
        )
        return system, user

    def parse_output(self, text: str) -> List[AutomationScript]:
        items = self._parse_json(text)
        return [
            AutomationScript(
                title=i.get("title", ""),
                test_case_id=i.get("testCaseId", ""),
                file_path=i.get("filePath", ""),
                code=i.get("code", ""),
            )
            for i in items
        ]

    def fallback(
        self,
        test_cases: List[TestCase],
        framework: str,
        fw_structure: Optional[str],
        grounding: GroundingContext,
    ) -> List[AutomationScript]:
        return [
            AutomationScript(
                title=tc.title,
                test_case_id=tc.id,
                file_path=self._file_path(framework, tc),
                code=self._gen_code(tc, framework),
            )
            for tc in test_cases[:3]
        ]

    @staticmethod
    def _file_path(fw: str, tc: TestCase) -> str:
        slug = tc.id.lower().replace(" ", "-")
        if fw == "Playwright": return f"tests/e2e/auth/{slug}.spec.ts"
        if fw == "Cypress":    return f"cypress/e2e/auth/{slug}.cy.ts"
        if fw == "PyTest":     return f"tests/integration/test_{slug}.py"
        if fw == "Jest":       return f"src/__tests__/auth/{slug}.test.ts"
        return f"tests/{slug}.test.js"

    @staticmethod
    def _gen_code(tc: TestCase, fw: str) -> str:
        if fw == "Playwright":
            return (
                f"import {{ test, expect }} from '@playwright/test';\n"
                f"import {{ LoginPage }} from '../pages/LoginPage';\n\n"
                f"test.describe('{tc.title}', () => {{\n"
                f"  test('{tc.id}', async ({{ page }}) => {{\n"
                f"    // {tc.domain_note}\n"
                f"    const loginPage = new LoginPage(page);\n"
                f"    await loginPage.goto();\n"
                f"    await loginPage.login('user@corp.com', 'SecurePass!1');\n"
                f"    await expect(page).toHaveURL(/dashboard/);\n"
                f"  }});\n"
                f"}});"
            )
        if fw == "PyTest":
            return (
                f"import pytest\n"
                f"from pages.LoginPage import LoginPage\n\n"
                f"def test_{tc.id.lower()}(driver):\n"
                f"    \"\"\"{tc.title}\n    {tc.domain_note}\"\"\"\n"
                f"    login = LoginPage(driver)\n"
                f"    login.navigate()\n"
                f"    login.login('user@corp.com', 'SecurePass!1')\n"
                f"    assert '/dashboard' in driver.current_url\n"
            )
        return f"// {fw} — {tc.title}\n// {tc.id}\nconsole.log('Run: {tc.id}');"


# ── Security Analyst ───────────────────────────────────────────────────────────

class SecurityAgent(BaseAgent):
    agent_id = "security"

    def build_prompt(
        self, req: str, test_cases: List[TestCase], grounding: GroundingContext
    ) -> tuple[str, str]:
        import json
        system = (
            "You are an OWASP-certified application security engineer.\n"
            "Analyse requirement and test cases for threats mapped to OWASP Top 10 2021.\n"
            "Return ONLY valid JSON (no fences):\n"
            '{"summary":"","findings":[{"category":"","severity":"CRITICAL|HIGH|MEDIUM|LOW|INFO",'
            '"owaspRef":"A0X:2021-Name","title":"","description":"","mitigationNote":""}]}'
        )
        user = (
            f"Requirement:\n{req}\n\n"
            f"Test Cases:\n{json.dumps([tc.model_dump() for tc in test_cases])}"
            f"{grounding.block}"
        )
        return system, user

    def parse_output(self, text: str) -> SecurityReport:
        d = self._parse_json(text)
        findings = []
        for f in d.get("findings", []):
            try:
                findings.append(SecurityFinding(
                    category=f.get("category", ""),
                    severity=SecuritySeverity(f.get("severity", "INFO")),
                    owasp_ref=f.get("owaspRef", ""),
                    title=f.get("title", ""),
                    description=f.get("description", ""),
                    mitigation_note=f.get("mitigationNote", ""),
                ))
            except Exception:
                continue
        return SecurityReport(summary=d.get("summary", ""), findings=findings)

    def fallback(self, *args, **kwargs) -> SecurityReport:
        return SecurityReport(
            summary="OWASP Top 10 2021 baseline security analysis.",
            findings=[
                SecurityFinding(category="Injection", severity=SecuritySeverity.CRITICAL,
                                owasp_ref="A03:2021", title="SQL/NoSQL injection surface",
                                description="All input fields must use parameterised queries.",
                                mitigation_note="Parameterise DB queries; WAF injection rules."),
                SecurityFinding(category="Broken Authentication", severity=SecuritySeverity.HIGH,
                                owasp_ref="A07:2021", title="No brute-force protection",
                                description="Login endpoint must enforce account lockout.",
                                mitigation_note="Rate-limit + exponential delay after 3 failures."),
                SecurityFinding(category="Security Misconfiguration", severity=SecuritySeverity.MEDIUM,
                                owasp_ref="A05:2021", title="CSRF token absent",
                                description="All state-changing requests must include CSRF token.",
                                mitigation_note="SameSite=Strict cookies + per-session CSRF token."),
                SecurityFinding(category="Logging & Monitoring", severity=SecuritySeverity.MEDIUM,
                                owasp_ref="A09:2021", title="Auth events not audited",
                                description="Failed logins must be forwarded to SIEM.",
                                mitigation_note="Structured logs: timestamp, IP, user, outcome."),
            ]
        )
