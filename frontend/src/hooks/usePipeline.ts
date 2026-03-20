// hooks/usePipeline.ts — pipeline execution hook
import { useCallback } from 'react';
import { apiClient } from '../api/client';
import { usePipelineStore } from '../store/pipeline';

export function usePipeline() {
  const store = usePipelineStore();

  const run = useCallback(async () => {
    if (store.status === 'running' || store.status === 'preflight') return;

    store.reset();
    store.setStatus('preflight');
    store.addLog('Pipeline', '═══ PHASE 0: GROUNDING PRE-FLIGHT ═══', 'gnd');

    try {
      const request = {
        requirement: store.requirement,
        grounding: store.grounding,
        framework: store.framework,
        fw_structure: store.fwStructure || undefined,
        global_model: store.globalModel,
        agent_models: store.agentModels,
      };

      store.setStatus('running');
      store.addLog('Pipeline', '═══ PHASES 1–7: AGENTS STARTING ═══', 'info');

      // Update agent statuses as we wait
      const AGENTS = ['master', 'analyser', 'testcase', 'gherkin', 'data', 'scripts', 'security'];
      AGENTS.forEach((id) => store.setAgentStatus(id, 'idle', 'Queued…'));

      store.setAgentStatus('master', 'active', 'Planning pipeline…');
      store.addLog('Master Orchestrator', 'Analysing requirement + locked grounding…', 'master');

      const response = await apiClient.runPipeline(request);
      const result = response.data;

      // Reflect agent meta from response
      result.agent_meta.forEach((meta) => {
        store.setAgentStatus(
          meta.agent_id,
          meta.error && !meta.fallback_used ? 'error' : 'done',
          meta.fallback_used
            ? `Fallback used · ${meta.duration_ms}ms`
            : `✓ ${meta.duration_ms}ms · ${meta.model_used.split('-').slice(-2).join('-')}`
        );
        store.addLog(
          meta.agent_id,
          meta.fallback_used
            ? `Fallback · ${meta.duration_ms}ms`
            : `Done · ${meta.model_used} · ${meta.duration_ms}ms`,
          meta.fallback_used ? 'warn' : 'ok'
        );
      });

      result.warnings.forEach((w) => store.addLog('Pipeline', w, 'warn'));
      store.addLog(
        'Pipeline',
        `✅ Complete · ${result.test_cases.length} tests · ${result.duration_ms}ms`,
        'ok'
      );

      store.setResult(result);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Unknown error';
      store.setError(msg);
      store.addLog('Pipeline', `❌ Error: ${msg}`, 'err');
    }
  }, [store]);

  const validateGrounding = useCallback(async () => {
    try {
      const res = await apiClient.validateGrounding(store.grounding, store.globalModel);
      return res.data;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Validation failed';
      store.addLog('Grounding', msg, 'err');
      return null;
    }
  }, [store.grounding, store.globalModel]);

  return { run, validateGrounding };
}
