import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { GitBranch, Radar } from 'lucide-react';
import { DemoBanner, EmptyState, LoadingSkeleton, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { CausalGraph } from '../../components/intelligence/CausalGraph';
import { PropagationGraph } from '../../components/intelligence/PropagationGraph';
import { apiRequest } from '../../services/api';
import { formatPct, titleCase } from '../../utils/cn';

export function CausalPropagationPage() {
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState<'causal' | 'propagation'>('causal');

  const { data: runsData, isLoading: runsLoading } = useQuery({
    queryKey: ['analysis-runs'],
    queryFn: () => apiRequest<{ items: any[] }>('/analysis'),
  });
  const runs = runsData?.items || [];
  const activeRunId = params.get('analysis') || runs[0]?.id || '';

  const { data: detail, isLoading } = useQuery({
    queryKey: ['analysis-detail', activeRunId],
    queryFn: () => apiRequest<any>(`/analysis/${activeRunId}`),
    enabled: !!activeRunId,
  });

  if (runsLoading) return <LoadingSkeleton rows={4} />;

  return (
    <div className="animate-fade-in">
      {detail?.is_demo && <DemoBanner />}

      <PageHeader
        title="Causal Failure & Propagation Intelligence"
        subtitle="Bayesian competing-hypothesis graph, Adaptive Sensor recommendations, and NetworkX component failure propagation paths."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Causal & Propagation' }]}
      />

      {runs.length === 0 ? (
        <EmptyState icon={GitBranch} title="No analyses available" description="Run Fault Intelligence on an asset first to generate Bayesian causal graphs and propagation paths." />
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <select
              value={activeRunId}
              onChange={(e) => setParams({ analysis: e.target.value })}
              className="pq-input max-w-sm text-xs"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.asset_code} — {titleCase(r.primary_hypothesis)} ({r.anomaly_count} anoms)
                </option>
              ))}
            </select>

            <div className="flex rounded-lg border border-[#27354A] bg-[#101827] p-0.5">
              <button onClick={() => setTab('causal')} className={`rounded-md px-3 py-1.5 text-xs font-medium ${tab === 'causal' ? 'bg-[#00D5FF]/20 text-[#00D5FF]' : 'text-[#9AAAC0]'}`}>
                Bayesian Causal Graph
              </button>
              <button onClick={() => setTab('propagation')} className={`rounded-md px-3 py-1.5 text-xs font-medium ${tab === 'propagation' ? 'bg-[#00D5FF]/20 text-[#00D5FF]' : 'text-[#9AAAC0]'}`}>
                Failure Propagation (NetworkX)
              </button>
            </div>
          </div>

          {isLoading || !detail ? <LoadingSkeleton rows={4} /> : tab === 'causal' ? (
            <div className="space-y-5">
              <div className="pq-card p-5">
                <h3 className="mb-3 text-base font-semibold text-white">Bayesian Hypothesis → Symptom Causal Network</h3>
                <CausalGraph
                  nodes={detail.causal?.causal_graph?.nodes || []}
                  edges={detail.causal?.causal_graph?.edges || []}
                />
                <div className="mt-4">
                  <TrustNote text={detail.causal?.disclaimer || 'Statistical association does NOT confirm physical causation without field testing.'} />
                </div>
              </div>

              <div className="grid gap-4 lg:grid-cols-2">
                <div className="pq-card p-5">
                  <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
                    <Radar className="h-4 w-4 text-[#00E0B8]" /> Adaptive Sensor Intelligence
                  </h3>
                  <p className="mb-3 text-xs text-[#9AAAC0]">Additional measurements ranked by expected power to discriminate between top competing hypotheses:</p>
                  <div className="space-y-2.5">
                    {(detail.causal?.adaptive_sensor_recommendations || []).map((rec: any, i: number) => (
                      <div key={i} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-white">{rec.measurement}</span>
                          <StatusBadge status={rec.expected_info_gain === 'high' ? 'critical' : 'medium'} />
                        </div>
                        <div className="mt-1 text-[11px] text-[#9AAAC0]">Separates: {rec.discriminates_between.join(' vs ')}</div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="pq-card p-5">
                  <h3 className="mb-3 text-sm font-semibold text-white">Posterior Comparison</h3>
                  <div className="space-y-2.5">
                    {(detail.hypotheses || []).map((h: any) => (
                      <div key={h.id} className="text-xs">
                        <div className="flex justify-between mb-1">
                          <span className="text-white">{h.title}</span>
                          <span className="font-mono text-[#00D5FF]">{formatPct(h.bayesian_posterior)}</span>
                        </div>
                        <div className="h-2 rounded-full bg-[#27354A]">
                          <div className="h-2 rounded-full bg-gradient-to-r from-[#00D5FF] to-[#00E0B8]" style={{ width: `${(h.bayesian_posterior || 0) * 100}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="pq-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-semibold text-white">AHU Component Dependency &amp; Potential Blast Radius</h3>
                <span className="rounded border border-[#FF5268]/35 bg-[#FF5268]/10 px-2.5 py-0.5 font-mono text-[11px] text-[#FF8596]">
                  Origin: {titleCase(detail.propagation?.origin_component)}
                </span>
              </div>
              <PropagationGraph
                nodes={detail.propagation?.nodes || []}
                edges={detail.propagation?.edges || []}
              />
              <div className="rounded-lg border border-[#27354A] bg-[#0F1826] p-4 text-xs">
                <div className="font-semibold text-white mb-2">Assumed Propagation Paths &amp; Downstream Components</div>
                <div className="space-y-1.5 font-mono text-[11px] text-[#FFB547]">
                  {(detail.propagation?.propagation_paths || []).map((path: string[], idx: number) => (
                    <div key={idx}>{path.map((p) => titleCase(p)).join('  →  ')}</div>
                  ))}
                </div>
                <ul className="mt-3 space-y-1 text-[11px] text-[#9AAAC0]">
                  {(detail.propagation?.assumptions || []).map((a: string, i: number) => <li key={i}>• {a}</li>)}
                </ul>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
