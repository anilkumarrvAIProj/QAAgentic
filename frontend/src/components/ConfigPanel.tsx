// components/ConfigPanel.tsx
import React, { useState } from 'react';
import { usePipelineStore } from '../store/pipeline';
import { usePipeline } from '../hooks/usePipeline';
import type { Framework } from '../types';

const FRAMEWORKS: Framework[] = ['Playwright', 'Cypress', 'Selenium', 'PyTest', 'Jest'];

const FW_DEFAULTS: Record<Framework, string> = {
  Playwright: `tests/\n  e2e/\n    auth/\n      login.spec.ts\n  pages/\n    LoginPage.ts\nplaywright.config.ts`,
  Cypress:    `cypress/\n  e2e/\n    auth/\n      login.cy.ts\n  pages/\n    LoginPage.ts\ncypress.config.ts`,
  Selenium:   `tests/\n  pages/\n    LoginPage.py\n  tests/\n    test_login.py\nconftest.py`,
  PyTest:     `tests/\n  unit/\n    test_auth.py\n  integration/\n    test_login.py\nconftest.py\npytest.ini`,
  Jest:       `src/\n  __tests__/\n    auth/\n      login.test.ts\n  __mocks__/\n    api.ts\njest.config.ts`,
};

const AGENT_LIST = [
  { id: 'master',   name: '🧠 Master',    },
  { id: 'analyser', name: '🔍 Analyser',  },
  { id: 'testcase', name: '🧪 Test Cases',},
  { id: 'gherkin',  name: '🥒 Gherkin',  },
  { id: 'data',     name: '📊 Data',      },
  { id: 'scripts',  name: '⚙️ Scripts',   },
  { id: 'security', name: '🔐 Security',  },
];

export default function ConfigPanel() {
  const store = usePipelineStore();
  const { run, validateGrounding } = usePipeline();
  const [validateResult, setValidateResult] = useState<{score:number;quality:string;recommendation:string}|null>(null);
  const [validating, setValidating] = useState(false);

  const busy = store.status === 'running' || store.status === 'preflight';

  const handleValidate = async () => {
    setValidating(true);
    const r = await validateGrounding();
    if (r) setValidateResult({ score: r.score, quality: r.quality, recommendation: r.recommendation });
    setValidating(false);
  };

  const handleFwSelect = (fw: Framework) => {
    store.setFramework(fw);
    if (!store.fwStructure) store.setFwStructure(FW_DEFAULTS[fw]);
  };

  return (
    <div style={{ width: 340, minWidth: 340, borderRight: '1px solid var(--b1)', overflowY: 'auto', background: 'var(--s1)', display: 'flex', flexDirection: 'column' }}>

      {/* Requirement */}
      <div className="panel-section">
        <div className="section-label">Requirement</div>
        <textarea
          style={{ width: '100%', height: 90, fontSize: 12, fontFamily: 'var(--sans)', padding: '9px 11px', resize: 'none', borderRadius: 'var(--r)' }}
          placeholder="As a [user], I want to [action] so that [value]. Include acceptance criteria, business rules, compliance constraints…"
          value={store.requirement}
          maxLength={2000}
          onChange={(e) => store.setRequirement(e.target.value)}
        />
        <div className="char-count">{store.requirement.length} / 2000</div>
      </div>

      {/* Global Model */}
      <div className="panel-section">
        <div className="section-label">Global Model <span className="section-label-right">applies to all agents unless overridden</span></div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
          {store.availableModels.map((m) => (
            <div
              key={m.id}
              onClick={() => store.setGlobalModel(m.id)}
              style={{
                background: store.globalModel === m.id ? 'rgba(0,212,200,.05)' : 'var(--s2)',
                border: `1px solid ${store.globalModel === m.id ? 'var(--cyan)' : 'var(--b1)'}`,
                borderRadius: 'var(--r)', padding: '8px 12px', cursor: 'pointer', transition: 'all .15s',
                borderLeft: store.globalModel === m.id ? '3px solid var(--cyan)' : '1px solid var(--b1)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 2 }}>
                <span style={{ fontFamily: 'var(--mono)', fontSize: 11, fontWeight: 600 }}>{m.label}</span>
                <span style={{ fontFamily: 'var(--mono)', fontSize: 9, padding: '1px 6px', borderRadius: 3, background: 'var(--s3)', border: '1px solid var(--b1)', color: 'var(--txt3)' }}>{m.tier}</span>
              </div>
              <div style={{ fontSize: 10, color: 'var(--txt2)', lineHeight: 1.4 }}>{m.description}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Per-Agent Overrides */}
      <div className="panel-section">
        <div className="section-label">Per-Agent Model Override</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
          {AGENT_LIST.map((a) => (
            <div key={a.id} style={{ display: 'flex', alignItems: 'center', gap: 7, padding: '5px 9px', background: 'var(--s2)', border: '1px solid var(--b1)', borderRadius: 6 }}>
              <span style={{ fontFamily: 'var(--mono)', fontSize: 10, flex: 1, color: 'var(--txt2)' }}>{a.name}</span>
              <select
                style={{ background: 'var(--s3)', border: '1px solid var(--b1)', borderRadius: 5, color: 'var(--txt2)', fontFamily: 'var(--mono)', fontSize: 9, padding: '2px 5px' }}
                value={(store.agentModels as Record<string,string>)[a.id] || store.globalModel}
                onChange={(e) => store.setAgentModel(a.id, e.target.value)}
              >
                {store.availableModels.map((m) => (
                  <option key={m.id} value={m.id}>{m.label}</option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </div>

      {/* Grounding */}
      <div className="panel-section">
        <div className="section-label">Domain Grounding <span className="section-label-right">pre-flight validated before agents start</span></div>
        {([
          ['user_guide',  '📖', 'User Guide / Product Docs', 'User guides, workflows, product documentation…'],
          ['rules',       '⚖️', 'Business Rules & Compliance', 'SLAs, GDPR/HIPAA/PCI DSS, regulatory constraints…'],
          ['api_schema',  '🔌', 'API Contracts & Schemas', 'Endpoints, request/response schemas, field names, HTTP codes…'],
          ['defects',     '🐛', 'Defects & Regression History', 'Known bugs, regression risks, previously failed test areas…'],
        ] as [keyof typeof store.grounding, string, string, string][]).map(([key, icon, label, placeholder]) => (
          <div key={key} style={{ marginBottom: 10 }}>
            <div style={{ fontSize: 10, fontWeight: 600, color: 'var(--txt2)', marginBottom: 4 }}>{icon} {label}</div>
            <textarea
              style={{ width: '100%', height: 56, fontSize: 11, fontFamily: 'var(--sans)', padding: '8px 10px', resize: 'none', borderRadius: 'var(--r)' }}
              placeholder={placeholder}
              value={(store.grounding as Record<string,string>)[key] || ''}
              maxLength={1500}
              onChange={(e) => store.setGrounding({ [key]: e.target.value })}
            />
          </div>
        ))}

        {validateResult && (
          <div className={`alert ${validateResult.score >= 60 ? 'alert-ok' : 'alert-warn'}`} style={{ marginTop: 8 }}>
            Score: {validateResult.score}/100 · {validateResult.quality} · {validateResult.recommendation}
          </div>
        )}

        <button className="btn-secondary" style={{ width: '100%', marginTop: 6, padding: '6px', textAlign: 'center' }} onClick={handleValidate} disabled={validating}>
          {validating ? '⟳ Validating…' : '⚡ Pre-validate Grounding'}
        </button>
      </div>

      {/* Framework */}
      <div className="panel-section">
        <div className="section-label">Framework & Project Structure</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5,1fr)', gap: 4, marginBottom: 10 }}>
          {FRAMEWORKS.map((fw) => (
            <button
              key={fw}
              onClick={() => handleFwSelect(fw)}
              style={{
                background: store.framework === fw ? 'rgba(59,130,246,.1)' : 'var(--s2)',
                border: `1px solid ${store.framework === fw ? 'var(--blue)' : 'var(--b1)'}`,
                borderRadius: 6, color: store.framework === fw ? 'var(--blue)' : 'var(--txt3)',
                fontFamily: 'var(--mono)', fontSize: 9, padding: '5px 2px', transition: 'all .15s',
              }}
            >
              {fw}
            </button>
          ))}
        </div>
        <div style={{ fontSize: 10, fontWeight: 600, color: 'var(--txt2)', marginBottom: 5 }}>
          Project Folder Structure
          <span style={{ fontFamily: 'var(--mono)', fontSize: 9, fontWeight: 400, color: 'var(--txt3)', marginLeft: 6 }}>scripts align to this layout</span>
        </div>
        <textarea
          style={{ width: '100%', height: 100, fontSize: 10.5, fontFamily: 'var(--mono)', padding: '8px 10px', resize: 'vertical', borderRadius: 'var(--r)' }}
          placeholder="Paste your project folder structure…"
          value={store.fwStructure}
          maxLength={3000}
          onChange={(e) => store.setFwStructure(e.target.value)}
        />
        <div className="char-count">{store.fwStructure.length} / 3000</div>
      </div>

      {/* Run */}
      <div className="panel-section">
        <button className="btn-primary" style={{ width: '100%' }} onClick={run} disabled={busy}>
          {busy ? <><div className="spinner" /><span>Running…</span></> : '▶ Run QA Pipeline'}
        </button>
        {store.error && <div className="alert alert-error" style={{ marginTop: 8 }}>❌ {store.error}</div>}
        <div style={{ marginTop: 6, fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)' }}>
          Phase 0: Grounding gate → Phase 1–7: Agents
        </div>
      </div>

    </div>
  );
}
