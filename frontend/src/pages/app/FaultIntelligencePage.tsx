import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, AlertTriangle, CheckCircle2, Cpu, GitBranch, Play, Sparkles } from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  DemoBanner,
  EmptyState,
  LoadingSkeleton,
  PageHeader,
  StatusBadge,
  TrustNote,
} from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';
import { formatDateTime, formatPct, titleCase } from '../../utils/cn';

export function FaultIntelligencePage() {
  const [params, setParams] = useSearchParams();
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const [selectedAssetId, setSelectedAssetId] = useState('');
  const [modelFamily, setModelFamily] = useState<'random_forest' | 'xgboost'>('random_forest');

  const { data: assetsData } = useQuery({
    queryKey: ['assets-compact'],
    queryFn: () => apiRequest<{ items: Equipment[] }>('/assets?page_size=100'),
  });
  const { data: runsData, isLoading: runsLoading } = useQuery({
    queryKey: ['analysis-runs'],
    queryFn: () => apiRequest<{ items: any[] }>('/analysis'),
  });

  const assets = assetsData?.items || [];
  const runs = runsData?.items || [];
  const activeRunId = params.get('analysis') || runs[0]?.id || '';
  const assetToRun = selectedAssetId || assets[0]?.id || '';

  const { data: detail, isLoading: detailLoading } = useQuery({
    queryKey: ['analysis-detail', activeRunId],
    queryFn: () => apiRequest<any>(`/analysis/${activeRunId}`),
    enabled: !!activeRunId,
  });

  const runMut = useMutation({
    mutationFn: () =>
      apiRequest<any>('/analysis/run', {
        method: 'POST',
        body: JSON.stringify({ equipment_id: assetToRun, model_family: modelFamily }),
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['analysis-runs'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      qc.invalidateQueries({ queryKey: ['assets'] });
      setParams({ analysis: res.analysis_id });
      pushToast({
        type: res.status === 'abstained_low_trust' ? 'warning' : 'success',
        title: `Analysis ${titleCase(res.status)}`,
        message: `Primary hypothesis: ${titleCase(res.primary_hypothesis)}`,
      });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Analysis failed', message: e.message }),
  });

  const timercdMut = useMutation({
    mutationFn: () =>
      apiRequest<any>('/foundation/anomaly', {
        method: 'POST',
        body: JSON.stringify({
          equipment_id: assetToRun,
          channels: ['pressure_differential', 'airflow', 'fan_power', 'supply_air_temperature'],
          max_points: 240,
        }),
      }),
    onSuccess: (res) => {
      pushToast({
        type: 'success',
        title: `Time-RCD (${res.variant.toUpperCase()}) completed`,
        message: `Scored ${res.timesteps_scored} timesteps in ${res.latency_ms} ms on CPU PyTorch.`,
      });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Time-RCD error', message: e.message }),
  });

  const timercd = timercdMut.data;

  const shapChart = (detail?.explainability?.contributions || []).slice(0, 8).map((c: any) => ({
    feature: c.feature.replace(/_/g, ' ').slice(0, 22),
    shap: c.shap_value,
    value: c.feature_value,
  }));

  return (
    <div className="animate-fade-in">
      {detail?.is_demo && <DemoBanner />}

      <PageHeader
        title="Fault Intelligence"
        subtitle="Multi-stage anomaly detection, unknown-fault novelty gating, competing fault hypotheses, and SHAP explainability."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Fault Intelligence' }]}
        actions={
          <Link to={`/app/causal?analysis=${activeRunId}`} className="pq-btn-secondary text-xs">
            <GitBranch className="h-3.5 w-3.5" /> Open Causal &amp; Propagation Graph
          </Link>
        }
      />

      {/* Run Analysis Control Bar */}
      <div className="pq-card mb-5 grid gap-3 p-4 sm:grid-cols-12 sm:items-end">
        <div className="sm:col-span-5">
          <label className="mb-1 block text-xs text-[#9AAAC0]">Equipment Asset</label>
          <select value={assetToRun} onChange={(e) => setSelectedAssetId(e.target.value)} className="pq-input text-xs">
            {assets.map((a) => <option key={a.id} value={a.id}>{a.asset_code} — {a.name}</option>)}
          </select>
        </div>
        <div className="sm:col-span-4">
          <label className="mb-1 block text-xs text-[#9AAAC0]">Classification Model</label>
          <select value={modelFamily} onChange={(e) => setModelFamily(e.target.value as any)} className="pq-input text-xs">
            <option value="random_forest">Random Forest Baseline (+ SHAP TreeExplainer)</option>
            <option value="xgboost">XGBoost Classifier (+ SHAP TreeExplainer)</option>
          </select>
        </div>
        <div className="sm:col-span-3 flex gap-2">
          <button onClick={() => runMut.mutate()} disabled={runMut.isPending || !assetToRun} className="pq-btn-primary flex-1 text-xs">
            <Play className="h-3.5 w-3.5" /> {runMut.isPending ? 'Running...' : 'Investigate'}
          </button>
          <button
            onClick={() => timercdMut.mutate()}
            disabled={timercdMut.isPending || !assetToRun}
            title="Run real zero-shot Time-RCD PyTorch neural anomaly cross-check on CPU"
            className="pq-btn-secondary text-xs px-3"
          >
            <Cpu className="h-3.5 w-3.5 text-[#00E8BD]" /> {timercdMut.isPending ? 'Scoring...' : 'Time-RCD'}
          </button>
        </div>
      </div>

      {/* Live Zero-Shot Foundation Model Panel (thu-sail-lab/Time-RCD on CPU PyTorch) */}
      {timercd && (
        <div className="pq-card mb-5 border-[#00E8BD]/35 p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                <Cpu className="h-4 w-4 text-[#00E8BD]" /> Zero-Shot Foundation Model Cross-Check — <code className="font-mono text-[#00E8BD]">{timercd.model_id}</code>
              </h3>
              <p className="mt-0.5 text-[11px] text-[#9AAAC0]">
                Live PyTorch CPU forward pass ({timercd.variant.toUpperCase()}) • {timercd.timesteps_scored} timesteps • {timercd.latency_ms} ms • Channels: {(timercd.channels_used || []).join(', ')}
              </p>
            </div>
            <div className="flex gap-2 font-mono text-[11px]">
              <span className="rounded border border-[#27354A] bg-[#0A1222] px-2 py-1 text-[#00D5FF]">mean {timercd.summary?.mean_score}</span>
              <span className="rounded border border-[#27354A] bg-[#0A1222] px-2 py-1 text-[#FFB547]">max {timercd.summary?.max_score}</span>
              <span className="rounded border border-[#27354A] bg-[#0A1222] px-2 py-1 text-[#FF8596]">{timercd.summary?.elevated_points} elevated</span>
            </div>
          </div>
          <div className="h-[200px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={timercd.series || []}>
                <defs>
                  <linearGradient id="trcdGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#00E8BD" stopOpacity={0.45} />
                    <stop offset="100%" stopColor="#00E8BD" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                <XAxis dataKey="index" tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                <YAxis domain={[0, 1]} tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                <ReferenceLine y={0.5} stroke="#FF5268" strokeDasharray="4 4" label={{ value: '0.50 prob', fill: '#FF8596', fontSize: 10, position: 'insideTopRight' }} />
                <Area type="monotone" dataKey="score" name="Time-RCD Anomaly Score" stroke="#00E8BD" fill="url(#trcdGrad)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2.5"><TrustNote text={timercd.caveat} /></div>
        </div>
      )}

      {/* History Picker */}
      {runsLoading ? <LoadingSkeleton rows={2} /> : runs.length === 0 ? (
        <EmptyState icon={Activity} title="No analyses run yet" description="Upload validated telemetry and execute your first multi-stage fault investigation." />
      ) : (
        <>
          <div className="mb-5 flex gap-2 overflow-x-auto pb-1">
            {runs.slice(0, 10).map((r) => (
              <button
                key={r.id}
                onClick={() => setParams({ analysis: r.id })}
                className={`shrink-0 rounded-xl border px-3.5 py-2 text-left text-xs transition ${activeRunId === r.id ? 'border-[#00D5FF] bg-[#00D5FF]/10 text-white' : 'border-[#27354A] bg-[#151F31] text-[#9AAAC0] hover:border-[#00D5FF]/40'}`}
              >
                <div className="font-mono font-semibold text-[#00D5FF]">{r.asset_code}</div>
                <div className="text-[11px]">{titleCase(r.primary_hypothesis)}</div>
                <div className="text-[10px] text-[#6B7F99]">{r.anomaly_count} anoms • Trust {r.data_trust_score}</div>
              </button>
            ))}
          </div>

          {detailLoading || !detail ? <LoadingSkeleton rows={5} /> : (
            <div className="space-y-5">
              {/* Distinct output disclaimer header */}
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <div className="pq-card p-3.5"><div className="text-[10px] uppercase text-[#9AAAC0]">1. Data Trust</div><div className="mt-1 font-mono text-xl font-bold text-[#00E0B8]">{detail.data_trust_score}/100</div></div>
                <div className="pq-card p-3.5"><div className="text-[10px] uppercase text-[#9AAAC0]">2. Anomaly Events</div><div className="mt-1 font-mono text-xl font-bold text-white">{detail.anomaly_count} <span className="text-xs text-[#9AAAC0]">({formatPct(detail.anomaly_rate)})</span></div></div>
                <div className="pq-card p-3.5"><div className="text-[10px] uppercase text-[#9AAAC0]">3. Unknown Novelty</div><div className="mt-1 font-mono text-xl font-bold text-[#FFB547]">{detail.unknown_anomaly_count}</div></div>
                <div className="pq-card p-3.5"><div className="text-[10px] uppercase text-[#9AAAC0]">4. Primary Hypothesis</div><div className="mt-1 text-sm font-bold text-[#FF8596]">{titleCase(detail.primary_hypothesis)}</div></div>
                <div className="pq-card p-3.5"><div className="text-[10px] uppercase text-[#9AAAC0]">5. Uncertainty</div><div className="mt-1 font-mono text-xl font-bold text-[#00D5FF]">{detail.uncertainty_score ?? '—'} <span className="text-[10px] text-[#9AAAC0]">{titleCase(detail.confidence_level)}</span></div></div>
              </div>

              {detail.primary_hypothesis === 'unknown_anomaly' && (
                <div className="flex items-start gap-2.5 rounded-xl border border-[#FFB547]/45 bg-[#FFB547]/10 p-4 text-xs text-[#FFE0A8]">
                  <AlertTriangle className="h-5 w-5 shrink-0 text-[#FFB547]" />
                  <div>
                    <strong className="text-white">Unknown / Unclassified Anomaly Detected:</strong> Operating telemetry contains multi-sensor contradictions outside known fault categories. PREVENTIQ AI intentionally avoids forcing this event into an existing fault class and recommends high-resolution field inspection.
                  </div>
                </div>
              )}

              {/* SHAP Chart + Summary */}
              <div className="grid gap-4 lg:grid-cols-12">
                <div className="pq-card p-5 lg:col-span-7">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                      <Sparkles className="h-4 w-4 text-[#00D5FF]" /> SHAP Feature Attributions
                    </h3>
                    <span className="rounded border border-[#27354A] px-2 py-0.5 font-mono text-[10px] text-[#00E0B8]">
                      {detail.explainability?.method || 'unavailable'}
                    </span>
                  </div>
                  <div className="h-[260px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={shapChart} layout="vertical" margin={{ left: 10 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                        <XAxis type="number" tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                        <YAxis type="category" dataKey="feature" width={145} tick={{ fill: '#C7D3E3', fontSize: 10 }} />
                        <ReferenceLine x={0} stroke="#64748B" />
                        <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                        <Bar dataKey="shap" name="SHAP Contribution">
                          {shapChart.map((entry: any, i: number) => (
                            <Cell key={i} fill={entry.shap >= 0 ? '#FF5268' : '#00D5FF'} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="mt-2 text-xs text-[#9AAAC0]">{detail.explainability?.summary}</p>
                  <div className="mt-3"><TrustNote text={detail.explainability?.causal_disclaimer || 'Feature importance indicates statistical association inside the model, NOT proof of physical causality.'} /></div>
                </div>

                {/* Competing Hypotheses Cards */}
                <div className="pq-card p-5 lg:col-span-5">
                  <h3 className="mb-3 text-sm font-semibold text-white">Competing Fault Hypotheses (NOT Confirmed Diagnoses)</h3>
                  <div className="space-y-3 max-h-[370px] overflow-y-auto pr-1">
                    {(detail.hypotheses || []).map((h: any) => (
                      <div key={h.id} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-white">{h.title}</span>
                          <StatusBadge status={h.evidence_strength} />
                        </div>
                        <div className="mt-1.5 flex flex-wrap gap-3 font-mono text-[11px]">
                          <span className="text-[#00D5FF]">Bayes: {formatPct(h.bayesian_posterior)}</span>
                          <span className="text-[#00E0B8]">ML: {h.model_probability !== null ? formatPct(h.model_probability) : 'n/a'}</span>
                          <span className="text-[#9AAAC0]">Uncert: {h.uncertainty ?? '—'}</span>
                        </div>
                        {(h.evidence || []).filter((e: any) => e.polarity === 'supporting').slice(0, 2).map((e: any, i: number) => (
                          <div key={i} className="mt-1.5 flex items-start gap-1.5 text-[11px] text-[#A7F3D0]">
                            <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0" /> {e.observation}
                          </div>
                        ))}
                        {(h.evidence || []).filter((e: any) => e.polarity === 'contradicting').slice(0, 1).map((e: any, i: number) => (
                          <div key={i} className="mt-1 text-[11px] text-[#FDE68A]">• Contra: {e.observation}</div>
                        ))}
                        <div className="mt-1.5 border-t border-[#27354A]/60 pt-1.5 text-[11px] text-[#9AAAC0]">
                          <strong className="text-[#00D5FF]">Verify:</strong> {h.recommended_verification}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Anomaly Events Table */}
              <div className="pq-card overflow-x-auto p-5">
                <h3 className="mb-3 text-sm font-semibold text-white">Detected Anomaly Events (Top {Math.min(detail.anomalies?.length || 0, 20)})</h3>
                <table className="w-full min-w-[740px] text-left text-xs">
                  <thead className="border-b border-[#27354A] text-[11px] uppercase text-[#9AAAC0]">
                    <tr><th className="px-3 py-2">Timestamp</th><th className="px-3 py-2">Method</th><th className="px-3 py-2">Severity</th><th className="px-3 py-2">Score</th><th className="px-3 py-2">Sensors</th><th className="px-3 py-2">Detail</th></tr>
                  </thead>
                  <tbody className="divide-y divide-[#27354A]/50">
                    {(detail.anomalies || []).slice(0, 20).map((a: any) => (
                      <tr key={a.id}>
                        <td className="px-3 py-2 font-mono text-[11px] text-[#9AAAC0]">{formatDateTime(a.detected_at)}</td>
                        <td className="px-3 py-2 font-mono text-[#00E0B8]">{a.is_unknown_pattern ? 'UNKNOWN GATE' : a.method}</td>
                        <td className="px-3 py-2"><StatusBadge status={a.severity} /></td>
                        <td className="px-3 py-2 font-mono text-white">{Number(a.anomaly_score).toFixed(2)}</td>
                        <td className="px-3 py-2 font-mono text-[11px] text-[#9AAAC0]">{(a.affected_sensors || []).join(', ')}</td>
                        <td className="px-3 py-2 text-[#C7D3E3]">{a.description}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
