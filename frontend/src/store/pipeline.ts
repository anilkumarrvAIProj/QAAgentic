// store/pipeline.ts — Zustand global state
import { create } from 'zustand';
import type {
  AgentModelOverrides, Framework, GroundingInput,
  ModelConfig, PipelineResponse,
} from '../types';

type PipelineStatus = 'idle' | 'preflight' | 'running' | 'done' | 'error';

interface AgentStatus {
  state: 'idle' | 'active' | 'done' | 'error';
  detail: string;
}

interface PipelineStore {
  // Config
  requirement: string;
  grounding: GroundingInput;
  framework: Framework;
  fwStructure: string;
  globalModel: string;
  agentModels: AgentModelOverrides;
  availableModels: ModelConfig[];

  // Runtime
  status: PipelineStatus;
  agentStatuses: Record<string, AgentStatus>;
  result: PipelineResponse | null;
  error: string | null;
  logs: Array<{ time: string; agent: string; message: string; type: string }>;

  // Actions
  setRequirement: (v: string) => void;
  setGrounding: (g: Partial<GroundingInput>) => void;
  setFramework: (f: Framework) => void;
  setFwStructure: (s: string) => void;
  setGlobalModel: (m: string) => void;
  setAgentModel: (agent: string, model: string) => void;
  setAvailableModels: (models: ModelConfig[]) => void;
  setStatus: (s: PipelineStatus) => void;
  setAgentStatus: (agent: string, state: AgentStatus['state'], detail: string) => void;
  setResult: (r: PipelineResponse) => void;
  setError: (e: string) => void;
  addLog: (agent: string, message: string, type?: string) => void;
  reset: () => void;
}

const AGENT_IDS = ['master', 'analyser', 'testcase', 'gherkin', 'data', 'scripts', 'security'];
const defaultAgentStatuses = Object.fromEntries(
  AGENT_IDS.map((id) => [id, { state: 'idle' as const, detail: 'Idle' }])
);

export const usePipelineStore = create<PipelineStore>((set) => ({
  requirement: '',
  grounding: {},
  framework: 'Playwright',
  fwStructure: '',
  globalModel: 'claude-sonnet-4-20250514',
  agentModels: {},
  availableModels: [],
  status: 'idle',
  agentStatuses: defaultAgentStatuses,
  result: null,
  error: null,
  logs: [],

  setRequirement: (v) => set({ requirement: v }),
  setGrounding: (g) => set((s) => ({ grounding: { ...s.grounding, ...g } })),
  setFramework: (f) => set({ framework: f }),
  setFwStructure: (s) => set({ fwStructure: s }),
  setGlobalModel: (m) =>
    set((s) => ({
      globalModel: m,
      agentModels: Object.fromEntries(AGENT_IDS.map((id) => [id, m])),
    })),
  setAgentModel: (agent, model) =>
    set((s) => ({ agentModels: { ...s.agentModels, [agent]: model } })),
  setAvailableModels: (models) => set({ availableModels: models }),
  setStatus: (status) => set({ status }),
  setAgentStatus: (agent, state, detail) =>
    set((s) => ({
      agentStatuses: { ...s.agentStatuses, [agent]: { state, detail } },
    })),
  setResult: (result) => set({ result, status: 'done' }),
  setError: (error) => set({ error, status: 'error' }),
  addLog: (agent, message, type = 'info') =>
    set((s) => ({
      logs: [
        ...s.logs,
        { time: new Date().toTimeString().slice(0, 8), agent, message, type },
      ],
    })),
  reset: () =>
    set({
      status: 'idle',
      agentStatuses: defaultAgentStatuses,
      result: null,
      error: null,
      logs: [],
    }),
}));
