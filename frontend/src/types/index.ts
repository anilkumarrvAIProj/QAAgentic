// types/index.ts — TypeScript interfaces matching backend Pydantic schemas

export type TestCaseType = 'positive' | 'negative' | 'edge' | 'security' | 'compliance' | 'regression';
export type Priority = 'high' | 'medium' | 'low';
export type GroundingQuality = 'empty' | 'sparse' | 'ok' | 'rich';
export type SecuritySeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'INFO';
export type Framework = 'Playwright' | 'Cypress' | 'Selenium' | 'PyTest' | 'Jest';

export interface GroundingInput {
  user_guide?: string;
  rules?: string;
  api_schema?: string;
  defects?: string;
}

export interface AgentModelOverrides {
  master?: string;
  analyser?: string;
  testcase?: string;
  gherkin?: string;
  data?: string;
  scripts?: string;
  security?: string;
}

export interface PipelineRequest {
  requirement: string;
  grounding: GroundingInput;
  framework: Framework;
  fw_structure?: string;
  global_model: string;
  agent_models: AgentModelOverrides;
}

export interface GroundingPreflightResult {
  assembled: boolean;
  quality: GroundingQuality;
  token_estimate: number;
  fields_loaded: number;
  checks: Record<string, boolean>;
  warnings: string[];
}

export interface OrchestrationPlan {
  plan: string;
  grounding_status: string;
  agent_sequence: string;
  security_surface: string;
  compliance_flags: string;
  context_notes: string;
  skip_agents: string;
  raw: string;
}

export interface TestCase {
  id: string;
  title: string;
  type: TestCaseType;
  priority: Priority;
  preconditions: string;
  steps: string[];
  expected: string;
  domain_note: string;
  tags: string[];
}

export interface GherkinScenario {
  title: string;
  test_case_id: string;
  feature: string;
}

export interface TestDataSet {
  test_case_id: string;
  title: string;
  datasets: Record<string, unknown>[];
}

export interface AutomationScript {
  title: string;
  test_case_id: string;
  file_path: string;
  code: string;
}

export interface SecurityFinding {
  category: string;
  severity: SecuritySeverity;
  owasp_ref: string;
  title: string;
  description: string;
  mitigation_note: string;
}

export interface SecurityReport {
  summary: string;
  findings: SecurityFinding[];
}

export interface AgentRunMeta {
  agent_id: string;
  model_used: string;
  duration_ms: number;
  fallback_used: boolean;
  error?: string;
}

export interface PipelineResponse {
  run_id: string;
  duration_ms: number;
  grounding: GroundingPreflightResult;
  plan?: OrchestrationPlan;
  analysis?: Record<string, unknown>;
  test_cases: TestCase[];
  gherkin: GherkinScenario[];
  test_data: TestDataSet[];
  scripts: AutomationScript[];
  security?: SecurityReport;
  agent_meta: AgentRunMeta[];
  warnings: string[];
}

export interface ModelConfig {
  id: string;
  label: string;
  tier: string;
  max_context: number;
  description: string;
}
