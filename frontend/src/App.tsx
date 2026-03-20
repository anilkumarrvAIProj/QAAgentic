// src/App.tsx
import React, { useEffect } from 'react';
import { usePipelineStore } from './store/pipeline';
import { apiClient } from './api/client';
import ConfigPanel from './components/ConfigPanel';
import OrchestrationPanel from './components/OrchestrationPanel';
import OutputPanel from './components/OutputPanel';

export default function App() {
  const setAvailableModels = usePipelineStore((s) => s.setAvailableModels);

  useEffect(() => {
    apiClient.listModels().then((r) => setAvailableModels(r.data.models)).catch(() => {});
  }, []);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="header-left">
          <div className="logo-mark">⬡</div>
          <div>
            <div className="header-title">QA Agent Pipeline</div>
            <div className="header-sub">Grounding-First · Master Orchestration · v4.0 Enterprise</div>
          </div>
        </div>
        <div className="header-badges">
          <span className="badge badge-cyan">GROUNDING GATE</span>
          <span className="badge badge-violet">MASTER AGENT</span>
          <span className="badge badge-blue">FW ALIGNMENT</span>
          <span className="badge badge-green">API SECURED</span>
        </div>
      </header>

      <div className="app-body">
        <ConfigPanel />
        <OrchestrationPanel />
        <OutputPanel />
      </div>
    </div>
  );
}
