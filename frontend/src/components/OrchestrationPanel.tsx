// components/OrchestrationPanel.tsx
import React from 'react';
import { usePipelineStore } from '../store/pipeline';

const AGENTS = [
  { id: 'master',   name: 'Master Orchestrator', icon: '🧠', color: '#8b5cf6' },
  { id: 'analyser', name: 'Req Analyser',         icon: '🔍', color: '#3b82f6' },
  { id: 'testcase', name: 'Test Case Agent',       icon: '🧪', color: '#00d4c8' },
  { id: 'gherkin',  name: 'Gherkin Agent',         icon: '🥒', color: '#22c55e' },
  { id: 'data',     name: 'Test Data Agent',        icon: '📊', color: '#f59e0b' },
  { id: 'scripts',  name: 'Script Generator',       icon: '⚙️', color: '#ec4899' },
  { id: 'security', name: 'Security Analyst',       icon: '🔐', color: '#ef4444' },
];

export default function OrchestrationPanel() {
  const store = usePipelineStore();
  const result = store.result;

  const statusIcon = (state: string) =>
    state === 'active' ? '⟳' : state === 'done' ? '✓' : state === 'error' ? '✗' : '○';

  return (
    <div style={{ width: 280, minWidth: 280, borderRight: '1px solid var(--b1)', display: 'flex', flexDirection: 'column', background: 'var(--s1)', overflow: 'hidden' }}>
      <div style={{ padding: '12px 14px 8px', borderBottom: '1px solid var(--b1)', fontFamily: 'var(--mono)', fontSize: 10, fontWeight: 600, letterSpacing: '.08em', textTransform: 'uppercase', color: 'var(--txt3)', display: 'flex', justifyContent: 'space-between' }}>
        Orchestration
        <span style={{ fontWeight: 400, textTransform: 'none', letterSpacing: 0, fontSize: 10, color: 'var(--txt2)' }}>
          {store.status === 'running' || store.status === 'preflight' ? 'Running' : store.status === 'done' ? 'Complete' : 'Idle'}
        </span>
      </div>

      {/* Grounding Gate */}
      {result && (
        <div style={{ margin: '10px 12px 6px', background: result.grounding.assembled ? 'rgba(34,197,94,.03)' : 'rgba(245,158,11,.03)', border: `1px solid ${result.grounding.assembled ? 'rgba(34,197,94,.35)' : 'rgba(245,158,11,.35)'}`, borderRadius: 'var(--r)', padding: '10px 12px', position: 'relative', overflow: 'hidden' }}>
          <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 2, background: result.grounding.assembled ? 'linear-gradient(90deg,var(--green),var(--cyan))' : 'linear-gradient(90deg,var(--amber),var(--pink))' }} />
          <div style={{ fontFamily: 'var(--mono)', fontSize: 9, letterSpacing: '.08em', textTransform: 'uppercase', color: result.grounding.assembled ? 'var(--green)' : 'var(--amber)', marginBottom: 5 }}>
            🔒 Grounding Gate
          </div>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 11, fontWeight: 600, color: 'var(--txt2)', marginBottom: 3 }}>
            {result.grounding.assembled ? `Locked · ${result.grounding.quality}` : 'No grounding — generic mode'}
          </div>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)' }}>
            {result.grounding.fields_loaded}/4 fields · ~{result.grounding.token_estimate} tokens
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 3, marginTop: 6 }}>
            {Object.entries(result.grounding.checks || {}).map(([k, v]) => (
              <span key={k} style={{ fontFamily: 'var(--mono)', fontSize: 9, borderRadius: 3, padding: '1px 6px', background: v ? 'rgba(34,197,94,.08)' : 'rgba(239,68,68,.08)', border: `1px solid ${v ? 'rgba(34,197,94,.3)' : 'rgba(239,68,68,.3)'}`, color: v ? 'var(--green)' : 'var(--red)' }}>
                {k}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Plan summary */}
      {result?.plan && (
        <div style={{ margin: '0 12px 8px', background: 'rgba(139,92,246,.05)', border: '1px solid rgba(139,92,246,.2)', borderRadius: 'var(--r)', padding: '10px 12px', position: 'relative' }}>
          <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 2, background: 'linear-gradient(90deg,var(--violet),var(--blue))' }} />
          <div style={{ fontFamily: 'var(--mono)', fontSize: 9, letterSpacing: '.08em', textTransform: 'uppercase', color: 'var(--violet)', marginBottom: 5 }}>Master Agent</div>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 10, color: 'var(--txt2)', lineHeight: 1.6 }}>{result.plan.plan}</div>
        </div>
      )}

      {/* Agent routing list */}
      <div style={{ margin: '0 12px 8px', background: 'var(--s2)', border: '1px solid var(--b1)', borderRadius: 'var(--r)', overflow: 'hidden' }}>
        <div style={{ padding: '6px 12px', fontFamily: 'var(--mono)', fontSize: 9, fontWeight: 600, letterSpacing: '.08em', textTransform: 'uppercase', color: 'var(--txt3)', borderBottom: '1px solid var(--b1)', background: 'rgba(0,0,0,.2)' }}>
          Agent Routing
        </div>
        <div style={{ padding: 7 }}>
          {AGENTS.map((a, i) => {
            const agentSt = store.agentStatuses[a.id];
            const meta = result?.agent_meta.find((m) => m.agent_id === a.id);
            return (
              <div key={a.id} style={{ display: 'flex', alignItems: 'center', gap: 7, padding: '4px 6px', borderRadius: 5, marginBottom: 2, background: agentSt?.state === 'active' ? 'rgba(0,212,200,.06)' : 'transparent' }}>
                <span style={{ fontFamily: 'var(--mono)', fontSize: 10, color: 'var(--txt3)' }}>{i === 0 ? '▶' : '↳'}</span>
                <span style={{ fontFamily: 'var(--mono)', fontSize: 10, flex: 1, color: a.color }}>{a.icon} {a.name}</span>
                {meta && <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', background: 'var(--s3)', border: '1px solid var(--b1)', borderRadius: 3, padding: '1px 5px' }}>{meta.model_used.split('-').slice(1, 3).join('-')}</span>}
                <span style={{ fontSize: 11, width: 14, textAlign: 'center', color: agentSt?.state === 'done' ? 'var(--green)' : agentSt?.state === 'error' ? 'var(--red)' : agentSt?.state === 'active' ? 'var(--cyan)' : 'var(--txt3)' }}>
                  {statusIcon(agentSt?.state || 'idle')}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Agent status list */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '0 12px 12px' }}>
        {AGENTS.map((a) => {
          const st = store.agentStatuses[a.id];
          const meta = result?.agent_meta.find((m) => m.agent_id === a.id);
          return (
            <div key={a.id} style={{
              display: 'flex', alignItems: 'center', gap: 7, padding: '6px 9px',
              borderRadius: 6, marginBottom: 3,
              border: `1px solid ${st?.state === 'active' ? 'var(--cyan)' : st?.state === 'done' ? 'rgba(34,197,94,.3)' : st?.state === 'error' ? 'rgba(239,68,68,.3)' : 'var(--b1)'}`,
              background: st?.state === 'active' ? 'rgba(0,212,200,.04)' : st?.state === 'done' ? 'rgba(34,197,94,.03)' : st?.state === 'error' ? 'rgba(239,68,68,.03)' : 'var(--s2)',
              transition: 'all .3s',
            }}>
              <div style={{ fontSize: 13, width: 17, textAlign: 'center', flexShrink: 0 }}>{a.icon}</div>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontFamily: 'var(--mono)', fontSize: 10, fontWeight: 600 }}>{a.name}</div>
                <div style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', marginTop: 1 }}>
                  {st?.detail || 'Idle'}
                </div>
              </div>
              {meta && (
                <div style={{ fontFamily: 'var(--mono)', fontSize: 9, background: 'var(--s3)', border: '1px solid var(--b1)', borderRadius: 3, padding: '1px 5px', color: 'var(--txt3)', whiteSpace: 'nowrap', flexShrink: 0 }}>
                  {meta.model_used.includes('haiku') ? 'Haiku' : meta.model_used.includes('opus') ? 'Opus' : 'Sonnet'}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Run stats */}
      {result && (
        <div style={{ borderTop: '1px solid var(--b1)', padding: '8px 14px', display: 'flex', gap: 10, fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', background: 'var(--s1)' }}>
          <span>Tests <span style={{ color: 'var(--txt2)' }}>{result.test_cases.length}</span></span>
          <span>Findings <span style={{ color: 'var(--txt2)' }}>{result.security?.findings.length || 0}</span></span>
          <span>Time <span style={{ color: 'var(--txt2)' }}>{(result.duration_ms / 1000).toFixed(1)}s</span></span>
        </div>
      )}
    </div>
  );
}
