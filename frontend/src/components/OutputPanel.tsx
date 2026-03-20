// components/OutputPanel.tsx
import React, { useState } from 'react';
import { usePipelineStore } from '../store/pipeline';
import type { TestCase, GherkinScenario, TestDataSet, AutomationScript, SecurityFinding } from '../types';

type TabId = 'plan' | 'log' | 'tests' | 'gherkin' | 'data' | 'scripts' | 'security';

const TYPE_STYLE: Record<string, string> = {
  positive:   'rgba(34,197,94,.1)',
  negative:   'rgba(239,68,68,.1)',
  edge:       'rgba(245,158,11,.1)',
  security:   'rgba(0,212,200,.1)',
  compliance: 'rgba(59,130,246,.1)',
  regression: 'rgba(139,92,246,.1)',
};
const TYPE_COLOR: Record<string, string> = {
  positive: 'var(--green)', negative: 'var(--red)', edge: 'var(--amber)',
  security: 'var(--cyan)', compliance: 'var(--blue)', regression: 'var(--violet)',
};
const SEV_CLASS: Record<string, string> = {
  CRITICAL: 'sev-critical', HIGH: 'sev-high', MEDIUM: 'sev-medium', LOW: 'sev-low', INFO: 'sev-info',
};

function fmtGherkin(text: string) {
  return text
    .replace(/^(Feature:|Scenario:|Scenario Outline:|Background:|Examples:)/gm, '<span class="gk-keyword">$1</span>')
    .replace(/^(\s*)(Given|When|Then|And|But)(\s)/gm, '$1<span class="gk-keyword">$2</span>$3')
    .replace(/(@\w[\w-]*)/g, '<span class="gk-tag">$1</span>');
}

function CopyBtn({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      className="btn-secondary"
      style={{ fontSize: 9, padding: '3px 8px', borderColor: copied ? 'var(--green)' : undefined, color: copied ? 'var(--green)' : undefined }}
      onClick={() => { navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 2000); }}
    >
      {copied ? '✓' : '⧉ Copy'}
    </button>
  );
}

function ExportBtn({ label, onClick }: { label: string; onClick: () => void }) {
  return <button className="btn-secondary" style={{ display: 'flex', alignItems: 'center', gap: 3 }} onClick={onClick}>{label}</button>;
}

export default function OutputPanel() {
  const store = usePipelineStore();
  const result = store.result;
  const [activeTab, setActiveTab] = useState<TabId>('log');
  const [openTCs, setOpenTCs] = useState<Set<string>>(new Set());

  const tabs: Array<{ id: TabId; label: string; count: number | string }> = [
    { id: 'plan',     label: '📋 Plan',     count: result?.plan ? '✓' : '—' },
    { id: 'log',      label: '📡 Log',      count: store.logs.length },
    { id: 'tests',    label: '🧪 Tests',    count: result?.test_cases.length || 0 },
    { id: 'gherkin',  label: '🥒 Gherkin',  count: result?.gherkin.length || 0 },
    { id: 'data',     label: '📊 Data',     count: result?.test_data.length || 0 },
    { id: 'scripts',  label: '⚙️ Scripts',  count: result?.scripts.length || 0 },
    { id: 'security', label: '🔐 Security', count: result?.security?.findings.length || 0 },
  ];

  // exports
  const expJSON = () => {
    if (!result) return;
    const b = new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `qa-pipeline-${result.run_id}.json`; a.click();
  };
  const expFeature = () => {
    if (!result) return;
    const s = result.gherkin.map((g) => g.feature).join('\n\n');
    const b = new Blob([s], { type: 'text/plain' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `qa-scenarios-${Date.now()}.feature`; a.click();
  };
  const expMD = () => {
    if (!result) return;
    let md = `# QA Pipeline Report\n_Run ID: ${result.run_id} · ${new Date().toISOString()}_\n\n`;
    result.test_cases.forEach((tc) => { md += `## ${tc.id}: ${tc.title}\n- **Type:** ${tc.type} | **Priority:** ${tc.priority}\n- ${tc.expected}\n\n`; });
    (result.security?.findings || []).forEach((f) => { md += `## [${f.severity}] ${f.title}\n${f.description}\n\n`; });
    const b = new Blob([md], { type: 'text/markdown' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `qa-report-${Date.now()}.md`; a.click();
  };

  const toggleTC = (id: string) => setOpenTCs((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      <div className="tabs-bar">
        {tabs.map((t) => (
          <button key={t.id} className={`tab-item ${activeTab === t.id ? 'active' : ''}`} onClick={() => setActiveTab(t.id)}>
            {t.label} <span className="tab-count">{t.count}</span>
          </button>
        ))}
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: '14px 16px' }}>

        {/* PLAN */}
        {activeTab === 'plan' && (
          !result?.plan
            ? <div className="empty-state"><div className="empty-icon">📋</div><div className="empty-title">No plan yet</div><div className="empty-sub">Run the pipeline to generate Master Agent plan</div></div>
            : <div style={{ background: 'var(--s2)', border: '1px solid var(--b1)', borderLeft: '3px solid var(--cyan)', borderRadius: 'var(--r)', padding: '14px 16px', fontFamily: 'var(--mono)', fontSize: 11, lineHeight: 1.75, whiteSpace: 'pre-wrap', color: 'var(--txt2)' }}>
                {result.plan.raw}
              </div>
        )}

        {/* LOG */}
        {activeTab === 'log' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            {store.logs.length === 0
              ? <div style={{ color: 'var(--txt3)', fontFamily: 'var(--mono)', fontSize: 10, padding: '6px 0' }}>Pipeline idle.</div>
              : store.logs.map((l, i) => (
                <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: 8, fontFamily: 'var(--mono)', fontSize: 10, padding: '3px 0', borderBottom: '1px solid rgba(255,255,255,.025)' }}>
                  <span style={{ color: 'var(--txt3)', flexShrink: 0, width: 68 }}>{l.time}</span>
                  <span style={{ fontWeight: 600, flexShrink: 0, width: 128, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', color: l.type === 'ok' ? 'var(--green)' : l.type === 'warn' ? 'var(--amber)' : l.type === 'err' ? 'var(--red)' : l.type === 'master' ? 'var(--violet)' : l.type === 'gnd' ? 'var(--pink)' : 'var(--cyan)' }}>{l.agent}</span>
                  <span style={{ color: 'var(--txt2)', flex: 1 }}>{l.message}</span>
                </div>
              ))
            }
          </div>
        )}

        {/* TEST CASES */}
        {activeTab === 'tests' && (
          !result?.test_cases.length
            ? <div className="empty-state"><div className="empty-icon">🧪</div><div className="empty-title">No test cases yet</div></div>
            : <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
                {result.test_cases.map((tc) => (
                  <div key={tc.id} style={{ background: 'var(--s2)', border: '1px solid var(--b1)', borderRadius: 'var(--r)', overflow: 'hidden' }}>
                    <div style={{ padding: '9px 13px', display: 'flex', alignItems: 'center', gap: 7, cursor: 'pointer' }} onClick={() => toggleTC(tc.id)}>
                      <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', minWidth: 42 }}>{tc.id}</span>
                      <span style={{ flex: 1, fontWeight: 500, fontSize: 12 }}>{tc.title}</span>
                      <span style={{ fontFamily: 'var(--mono)', fontSize: 8, borderRadius: 3, padding: '1px 6px', textTransform: 'uppercase', background: TYPE_STYLE[tc.type] || 'var(--s3)', color: TYPE_COLOR[tc.type] || 'var(--txt2)' }}>{tc.type}</span>
                      <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: tc.priority === 'high' ? 'var(--red)' : tc.priority === 'medium' ? 'var(--amber)' : 'var(--txt3)' }}>{tc.priority.toUpperCase()}</span>
                      <span style={{ color: 'var(--txt3)', fontSize: 10, transition: 'transform .2s', transform: openTCs.has(tc.id) ? 'rotate(90deg)' : 'none' }}>›</span>
                    </div>
                    {openTCs.has(tc.id) && (
                      <div style={{ padding: '9px 13px 11px', borderTop: '1px solid var(--b1)' }}>
                        <div style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', textTransform: 'uppercase', marginBottom: 3 }}>Preconditions</div>
                        <div style={{ fontSize: 11, color: 'var(--txt2)', marginBottom: 8 }}>{tc.preconditions || '—'}</div>
                        <div style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', textTransform: 'uppercase', marginBottom: 3 }}>Steps</div>
                        <ol style={{ listStyle: 'none', counterReset: 'step', marginBottom: 8 }}>
                          {tc.steps.map((s, i) => <li key={i} style={{ counterIncrement: 'step', padding: '2px 0 2px 22px', position: 'relative', fontSize: 11, color: 'var(--txt2)' }}><span style={{ position: 'absolute', left: 0, fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', background: 'var(--s3)', border: '1px solid var(--b1)', borderRadius: 3, width: 15, textAlign: 'center', lineHeight: '13px', top: 3, display: 'block' }}>{i+1}</span>{s}</li>)}
                        </ol>
                        <div style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', textTransform: 'uppercase', marginBottom: 3 }}>Expected</div>
                        <div style={{ fontSize: 11, color: 'var(--txt2)', marginBottom: 7 }}>{tc.expected}</div>
                        {tc.domain_note && <div style={{ background: 'rgba(0,212,200,.04)', border: '1px solid rgba(0,212,200,.15)', borderRadius: 5, padding: '5px 9px', fontSize: 11, color: 'var(--txt2)', fontStyle: 'italic', marginBottom: 7 }}>💡 {tc.domain_note}</div>}
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 3 }}>
                          {tc.tags.map((t) => <span key={t} style={{ fontFamily: 'var(--mono)', fontSize: 9, background: 'var(--s3)', border: '1px solid var(--b1)', borderRadius: 3, padding: '1px 5px', color: 'var(--txt3)' }}>#{t}</span>)}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
        )}

        {/* GHERKIN */}
        {activeTab === 'gherkin' && (
          !result?.gherkin.length
            ? <div className="empty-state"><div className="empty-icon">🥒</div><div className="empty-title">No Gherkin yet</div></div>
            : result.gherkin.map((g) => (
                <div key={g.test_case_id} style={{ background: 'var(--s2)', border: '1px solid var(--b1)', borderRadius: 'var(--r)', marginBottom: 8, overflow: 'hidden' }}>
                  <div style={{ padding: '8px 13px', borderBottom: '1px solid var(--b1)', fontWeight: 600, fontSize: 11, background: 'rgba(0,0,0,.15)', display: 'flex', justifyContent: 'space-between' }}>
                    {g.title}
                    <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)' }}>{g.test_case_id}</span>
                  </div>
                  <div style={{ padding: '11px 13px', fontFamily: 'var(--mono)', fontSize: 11, lineHeight: 1.75, whiteSpace: 'pre-wrap', color: 'var(--txt2)' }} dangerouslySetInnerHTML={{ __html: fmtGherkin(g.feature) }} />
                </div>
              ))
        )}

        {/* TEST DATA */}
        {activeTab === 'data' && (
          !result?.test_data.length
            ? <div className="empty-state"><div className="empty-icon">📊</div><div className="empty-title">No test data yet</div></div>
            : result.test_data.map((ds) => {
                const rows = ds.datasets || []; if (!rows.length) return null;
                const hdrs = Object.keys(rows[0]).filter((k) => k !== 'scenario' && k !== 'notes');
                return (
                  <div key={ds.test_case_id} style={{ background: 'var(--s2)', border: '1px solid var(--b1)', borderRadius: 'var(--r)', marginBottom: 8, overflow: 'hidden' }}>
                    <div style={{ padding: '8px 13px', borderBottom: '1px solid var(--b1)', fontWeight: 600, fontSize: 11, background: 'rgba(0,0,0,.15)', display: 'flex', justifyContent: 'space-between' }}>
                      {ds.title} <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)' }}>{ds.test_case_id}</span>
                    </div>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
                      <thead><tr>{['Scenario', ...hdrs, 'Notes'].map((h) => <th key={h} style={{ textAlign: 'left', padding: '5px 11px', fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', letterSpacing: '.06em', textTransform: 'uppercase', background: 'rgba(0,0,0,.18)', borderBottom: '1px solid var(--b1)' }}>{h}</th>)}</tr></thead>
                      <tbody>{rows.map((row, i) => (
                        <tr key={i}><td style={{ padding: '4px 11px', borderBottom: '1px solid rgba(255,255,255,.025)', color: 'var(--txt2)', fontFamily: 'var(--mono)', fontSize: 10 }}>{String(row.scenario)}</td>
                          {hdrs.map((h) => <td key={h} style={{ padding: '4px 11px', borderBottom: '1px solid rgba(255,255,255,.025)', color: row[h] == null ? 'var(--txt3)' : 'var(--txt2)', fontFamily: 'var(--mono)', fontSize: 10, fontStyle: row[h] == null ? 'italic' : 'normal' }}>{row[h] == null ? 'null' : String(row[h])}</td>)}
                          <td style={{ padding: '4px 11px', borderBottom: '1px solid rgba(255,255,255,.025)', color: 'var(--txt3)', fontFamily: 'var(--mono)', fontSize: 10 }}>{String(row.notes || '')}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  </div>
                );
              })
        )}

        {/* SCRIPTS */}
        {activeTab === 'scripts' && (
          !result?.scripts.length
            ? <div className="empty-state"><div className="empty-icon">⚙️</div><div className="empty-title">No scripts yet</div></div>
            : result.scripts.map((s) => (
                <div key={s.test_case_id} style={{ background: 'var(--s2)', border: '1px solid var(--b1)', borderRadius: 'var(--r)', marginBottom: 10, overflow: 'hidden' }}>
                  <div style={{ padding: '8px 13px', borderBottom: '1px solid var(--b1)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: 'rgba(0,0,0,.15)' }}>
                    <span style={{ fontWeight: 600, fontSize: 11 }}>{s.title}</span>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      {s.file_path && <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--cyan)' }}>{s.file_path}</span>}
                      <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)' }}>{s.test_case_id}</span>
                      {store.fwStructure && <span style={{ fontFamily: 'var(--mono)', fontSize: 9, padding: '1px 6px', borderRadius: 3, background: 'rgba(139,92,246,.1)', border: '1px solid rgba(139,92,246,.25)', color: 'var(--violet)' }}>⬡ Aligned</span>}
                      <CopyBtn text={s.code} />
                    </div>
                  </div>
                  <pre className="code-block">{s.code}</pre>
                </div>
              ))
        )}

        {/* SECURITY */}
        {activeTab === 'security' && (
          !result?.security?.findings.length
            ? <div className="empty-state"><div className="empty-icon">🔐</div><div className="empty-title">No security report yet</div></div>
            : (() => {
                const findings = [...result.security!.findings].sort((a, b) => {
                  const o: Record<string, number> = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3, INFO: 4 };
                  return (o[a.severity] || 4) - (o[b.severity] || 4);
                });
                const crit = findings.filter((f) => f.severity === 'CRITICAL').length;
                const high = findings.filter((f) => f.severity === 'HIGH').length;
                const groups: Record<string, SecurityFinding[]> = {};
                findings.forEach((f) => (groups[f.category] = groups[f.category] || []).push(f));
                return (
                  <>
                    {(crit || high) ? <div className="alert alert-error">⚠ {crit} Critical · {high} High severity findings require immediate remediation.</div> : <div className="alert alert-ok">✓ No critical or high severity findings.</div>}
                    <div style={{ background: 'var(--s2)', border: '1px solid var(--b1)', borderLeft: '3px solid var(--cyan)', borderRadius: 'var(--r)', padding: '11px 13px', fontSize: 12, color: 'var(--txt2)', marginBottom: 10, lineHeight: 1.5 }}>{result.security!.summary}</div>
                    {Object.entries(groups).map(([cat, items]) => (
                      <div key={cat} style={{ background: 'var(--s2)', border: '1px solid var(--b1)', borderRadius: 'var(--r)', marginBottom: 8, overflow: 'hidden' }}>
                        <div style={{ padding: '8px 13px', borderBottom: '1px solid var(--b1)', fontWeight: 600, fontSize: 11, background: 'rgba(0,0,0,.15)', display: 'flex', alignItems: 'center', gap: 5 }}>
                          🔐 {cat} <span style={{ marginLeft: 'auto', fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)' }}>{items.length} finding{items.length > 1 ? 's' : ''}</span>
                        </div>
                        <div style={{ padding: 8 }}>
                          {items.map((f, i) => (
                            <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: 7, padding: '6px 9px', background: 'var(--s3)', borderRadius: 5, border: '1px solid var(--b1)', marginBottom: 4 }}>
                              <span className={`sev ${SEV_CLASS[f.severity] || 'sev-info'}`}>{f.severity}</span>
                              <div>
                                <div style={{ fontWeight: 600, fontSize: 11, marginBottom: 2 }}>{f.title} <span style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)' }}>{f.owasp_ref}</span></div>
                                <div style={{ fontSize: 11, color: 'var(--txt2)', lineHeight: 1.45 }}>{f.description}</div>
                                {f.mitigation_note && <div style={{ fontSize: 10, color: 'var(--green)', marginTop: 3 }}>💊 {f.mitigation_note}</div>}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </>
                );
              })()
        )}

      </div>

      {/* Bottom export bar */}
      <div style={{ borderTop: '1px solid var(--b1)', padding: '7px 14px', display: 'flex', alignItems: 'center', gap: 7, background: 'var(--s1)', flexShrink: 0 }}>
        <ExportBtn label="⬇ JSON"     onClick={expJSON} />
        <ExportBtn label="⬇ .feature" onClick={expFeature} />
        <ExportBtn label="⬇ Markdown" onClick={expMD} />
        <div style={{ flex: 1 }} />
        {result && (
          <div style={{ fontFamily: 'var(--mono)', fontSize: 9, color: 'var(--txt3)', display: 'flex', gap: 10 }}>
            <span>Run <span style={{ color: 'var(--txt2)' }}>{result.run_id.slice(0, 8)}</span></span>
            <span>Tests <span style={{ color: 'var(--txt2)' }}>{result.test_cases.length}</span></span>
            <span>Time <span style={{ color: 'var(--txt2)' }}>{(result.duration_ms / 1000).toFixed(1)}s</span></span>
          </div>
        )}
      </div>
    </div>
  );
}
