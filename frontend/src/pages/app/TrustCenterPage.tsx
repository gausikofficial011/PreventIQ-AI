import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, AlertTriangle, CheckCircle2, Cpu, ShieldCheck } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DemoBanner, LoadingSkeleton, MetricCard, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { titleCase } from '../../utils/cn';

export function TrustCenterPage() {
  const [datasetKey, setDatasetKey] = useState<'lbnl_sdahu' | 'hvac_fdd_bench'>('lbnl_sdahu');
  const [modelFamily, setModelFamily] = useState<'xgboost' | 'random_forest'>('xgboost');

  const { data: trust, isLoading: tl } = useQuery({ queryKey: ['trust-overview'], queryFn: () => apiRequest<any>('/trust/overview') });
  const { data: modelsData, isLoading: ml } = useQuery({ queryKey: ['models'], queryFn: () => apiRequest<{ items: any[] }>('/models') });
  const { data: benchData } = useQuery({ queryKey: ['benchmarks-catalog'], queryFn: () => apiRequest<{ benchmarks: any[] }>('/benchmarks/catalog') });
  const { data: hfData } = useQuery({ queryKey: ['foundation-models'], queryFn: () => apiRequest<{ items: any[] }>('/foundation/models') });

  if (tl || ml) return <LoadingSkeleton rows={5} />;
  const models = modelsData?.items || [];
  const activeBench = (benchData?.benchmarks || []).find((b) => b.dataset_key === datasetKey);
  const activeMetrics = activeBench?.models?.[modelFamily];
  const cm: number[][] = activeMetrics?.confusion_matrix || [];
  const cmMax = Math.max(1, ...cm.flat());
  const classes: string[] = activeBench?.class_names || [];

  const perClassChart = (activeMetrics?.per_class || []).map((c: any) => ({
    name: titleCase(c.fault_class).replace('Cooling Coil ', 'CC '),
    Precision: Number((c.precision * 100).toFixed(1)),
    Recall: Number((c.recall * 100).toFixed(1)),
    F1: Number((c.f1_score * 100).toFixed(1)),
  }));

  const featChart = (activeMetrics?.top_features || []).slice(0, 8).map((f: any) => ({
    feature: f.feature,
    importance: Number((f.importance * 100).toFixed(2)),
  }));

  return (
    <div className="animate-fade-in space-y-6">
      {models.some((m) => m.is_demo_model) && <DemoBanner label="DEMO & REAL MODELS COEXIST — CHECK 'DEMO' BADGE AND PROVENANCE COLUMN PER ROW" />}

      <PageHeader
        title="Trust & Reliability Centre"
        subtitle="Model governance, real unseen-month confusion matrices, per-class F1, feature importances, foundation runtime status, and human oversight metrics."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Trust & Reliability' }]}
      />

      <div className="grid grid-cols-2 gap-3.5 md:grid-cols-4">
        <MetricCard label="Data Coverage" value={trust?.data_coverage_pct} suffix="%" decimals={1} icon={ShieldCheck} accent="cyan" />
        <MetricCard label="Avg Sensor Trust" value={trust?.average_sensor_trust} decimals={1} icon={CheckCircle2} accent="teal" />
        <MetricCard label="Unknown Fault Rate" value={trust?.unknown_fault_rate_pct} suffix="%" decimals={1} icon={AlertTriangle} accent="amber" />
        <MetricCard label="Avg Model Uncertainty" value={trust?.average_uncertainty} decimals={3} icon={Activity} accent="blue" />
      </div>

      {/* Real Benchmark Evaluation Explorer */}
      {activeBench && activeMetrics && (
        <div className="pq-card border-[#00D5FF]/30 p-5 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-white">Real Dataset Holdout Evaluation Explorer</h3>
              <p className="text-[11px] text-[#9AAAC0]">
                {activeBench.dataset} • Split: <code className="font-mono text-[#00E8BD]">{activeBench.split_strategy}</code> • Train {activeBench.train_rows?.toLocaleString()} / Test {activeBench.test_rows?.toLocaleString()}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <select value={datasetKey} onChange={(e) => setDatasetKey(e.target.value as any)} className="pq-input w-auto py-1.5 text-xs">
                <option value="lbnl_sdahu">LBNL SD-AHU (21 annual CSVs)</option>
                <option value="hvac_fdd_bench">HVAC-FDD-Bench (EnergyPlus)</option>
              </select>
              <select value={modelFamily} onChange={(e) => setModelFamily(e.target.value as any)} className="pq-input w-auto py-1.5 text-xs">
                <option value="xgboost">XGBoost</option>
                <option value="random_forest">Random Forest</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              ['Accuracy', `${(activeMetrics.accuracy * 100).toFixed(2)}%`, '#00D5FF'],
              ['Macro-F1', `${(activeMetrics.f1_macro * 100).toFixed(2)}%`, '#00E8BD'],
              ['Precision', `${(activeMetrics.precision_macro * 100).toFixed(2)}%`, '#F4F7FC'],
              ['Recall', `${(activeMetrics.recall_macro * 100).toFixed(2)}%`, '#F4F7FC'],
              ['ROC-AUC', activeMetrics.roc_auc_macro, '#23C98A'],
              ['Healthy FAR / ECE', `${(activeMetrics.false_alarm_rate * 100).toFixed(1)}% / ${activeMetrics.calibration_error_ece}`, '#FFB547'],
            ].map(([lbl, val, color]) => (
              <div key={String(lbl)} className="rounded-lg border border-[#27354A] bg-[#0A1222] p-3 text-center">
                <div className="text-[10px] uppercase text-[#9AAAC0]">{lbl}</div>
                <div className="mt-1 font-mono text-sm font-bold" style={{ color: String(color) }}>{val}</div>
              </div>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            {/* Per-Class F1 / Precision / Recall */}
            <div className="rounded-xl border border-[#27354A] bg-[#0A1222] p-4 lg:col-span-6">
              <div className="mb-2 text-xs font-semibold text-white">Per-Class Holdout Scores (%)</div>
              <div className="h-[260px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={perClassChart} margin={{ bottom: 28 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                    <XAxis dataKey="name" tick={{ fill: '#9AAAC0', fontSize: 9 }} angle={-18} textAnchor="end" interval={0} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                    <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Bar dataKey="Precision" fill="#3578FF" />
                    <Bar dataKey="Recall" fill="#00E8BD" />
                    <Bar dataKey="F1" fill="#00D5FF" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Top Feature Importances */}
            <div className="rounded-xl border border-[#27354A] bg-[#0A1222] p-4 lg:col-span-6">
              <div className="mb-2 text-xs font-semibold text-white">Top Model Feature Importances (%)</div>
              <div className="h-[260px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={featChart} layout="vertical" margin={{ left: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                    <XAxis type="number" tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                    <YAxis type="category" dataKey="feature" width={125} tick={{ fill: '#C7D3E3', fontSize: 10 }} />
                    <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                    <Bar dataKey="importance" name="Importance %" fill="#00E8BD" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Confusion Matrix Heatmap */}
          {cm.length > 0 && (
            <div className="rounded-xl border border-[#27354A] bg-[#0A1222] p-4 overflow-x-auto">
              <div className="mb-2 text-xs font-semibold text-white">Confusion Matrix (Rows = Actual, Cols = Predicted)</div>
              <table className="w-full min-w-[600px] border-separate border-spacing-1 text-center text-[11px]">
                <thead>
                  <tr>
                    <th className="p-1.5 text-left text-[#9AAAC0]">Actual \ Pred</th>
                    {classes.map((c) => (
                      <th key={c} className="p-1.5 font-mono text-[9.5px] text-[#9AAAC0] max-w-[90px] truncate" title={c}>
                        {titleCase(c).replace('Cooling Coil ', 'CC ')}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {cm.map((row, rIdx) => (
                    <tr key={rIdx}>
                      <td className="p-1.5 text-left font-mono text-[10px] text-[#C7D3E3] whitespace-nowrap">
                        {titleCase(classes[rIdx] || `c${rIdx}`).replace('Cooling Coil ', 'CC ')}
                      </td>
                      {row.map((val, cIdx) => {
                        const intensity = Math.min(1, val / cmMax);
                        const bg =
                          rIdx === cIdx
                            ? `rgba(0, 232, 189, ${0.12 + intensity * 0.68})`
                            : val > 0
                            ? `rgba(255, 82, 104, ${0.10 + intensity * 0.55})`
                            : 'rgba(21, 31, 49, 0.65)';
                        return (
                          <td key={cIdx} className="rounded px-2 py-2 font-mono text-white" style={{ background: bg }}>
                            {val.toLocaleString()}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <TrustNote text={activeBench.caveat} />
        </div>
      )}

      {/* Pretrained Foundation Model Live Runtime Table */}
      <div className="pq-card overflow-x-auto p-5">
        <h3 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
          <Cpu className="h-4 w-4 text-[#00E8BD]" /> Foundation Model Local Runtime Verification
        </h3>
        <table className="w-full min-w-[780px] text-left text-xs">
          <thead className="border-b border-[#27354A] text-[10px] uppercase text-[#9AAAC0]">
            <tr><th className="py-2 pr-3">Repository</th><th className="py-2 pr-3">Runtime</th><th className="py-2 pr-3">Forward Pass</th><th className="py-2 pr-3">Latency</th><th className="py-2">Honesty Note</th></tr>
          </thead>
          <tbody className="divide-y divide-[#27354A]/60">
            {(hfData?.items || []).map((m: any) => (
              <tr key={m.model_id}>
                <td className="py-2.5 pr-3 font-mono text-[#00D5FF]">{m.model_id}</td>
                <td className="py-2.5 pr-3 text-[#C7D3E3]">{m.runtime}</td>
                <td className="py-2.5 pr-3">
                  <StatusBadge status={m.forward_pass_executed ? 'passed' : m.status?.includes('defect') ? 'critical' : 'warning'} />
                </td>
                <td className="py-2.5 pr-3 font-mono text-white">{m.forward_pass_latency_ms ? `${m.forward_pass_latency_ms} ms` : '—'}</td>
                <td className="py-2.5 text-[11px] text-[#9AAAC0]">{m.forward_pass_note || m.known_limitations}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Model Registry */}
      <div className="pq-card overflow-x-auto p-5">
        <h3 className="mb-3 text-base font-semibold text-white">Model Registry &amp; Governance</h3>
        <table className="w-full min-w-[820px] text-left text-xs">
          <thead className="border-b border-[#27354A] text-[11px] uppercase text-[#9AAAC0]">
            <tr><th className="py-2.5 pr-3">Model</th><th className="py-2.5 pr-3">Version</th><th className="py-2.5 pr-3">Task</th><th className="py-2.5 pr-3">Provenance</th><th className="py-2.5 pr-3">Eval F1 / FAR</th><th className="py-2.5">Approval Status</th></tr>
          </thead>
          <tbody className="divide-y divide-[#27354A]/60">
            {models.map((m) => (
              <tr key={m.id}>
                <td className="py-3 pr-3 font-medium text-white">{m.model_name} {m.is_demo_model && <span className="ml-1 rounded bg-[#FFB547]/15 px-1 text-[9px] text-[#FFB547]">DEMO</span>}</td>
                <td className="py-3 pr-3 font-mono text-[#00D5FF]">{m.version}</td>
                <td className="py-3 pr-3 text-[#9AAAC0]">{titleCase(m.task_type)}</td>
                <td className="py-3 pr-3 text-[11px] text-[#9AAAC0] max-w-[220px] truncate" title={m.dataset_provenance}>{m.dataset_provenance}</td>
                <td className="py-3 pr-3 font-mono text-white">
                  {m.latest_evaluation ? `${m.latest_evaluation.f1_score} / ${m.latest_evaluation.false_alarm_rate}` : 'Unsupervised'}
                </td>
                <td className="py-3"><StatusBadge status={m.approval_status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="pq-card p-5 space-y-2 text-xs">
          <h3 className="text-sm font-semibold text-white">Human Review Statistics</h3>
          <div className="flex justify-between border-b border-[#27354A]/60 pb-1.5"><span className="text-[#9AAAC0]">Total Feedback Logged</span><span className="font-mono text-white">{trust?.human_review_stats?.total_feedback ?? 0}</span></div>
          <div className="flex justify-between border-b border-[#27354A]/60 pb-1.5"><span className="text-[#9AAAC0]">Verified for Learning</span><span className="font-mono text-[#23C98A]">{trust?.human_review_stats?.verified_feedback ?? 0}</span></div>
          <div className="flex justify-between border-b border-[#27354A]/60 pb-1.5"><span className="text-[#9AAAC0]">Abstained Analyses (Low Trust)</span><span className="font-mono text-[#FFB547]">{trust?.abstained_analyses ?? 0}</span></div>
          <div className="flex justify-between"><span className="text-[#9AAAC0]">Drift Status</span><span className="font-mono text-[#00D5FF]">{titleCase(trust?.drift_status)}</span></div>
        </div>
        <div className="pq-card p-5 space-y-2 text-xs">
          <h3 className="text-sm font-semibold text-white">Known System Limitations</h3>
          {(trust?.limitations || []).map((l: string, i: number) => <div key={i} className="text-[#C7D3E3]">• {l}</div>)}
          <TrustNote text="Newly trained candidate models never auto-deploy; authorized review and promotion are mandatory." />
        </div>
      </div>
    </div>
  );
}
