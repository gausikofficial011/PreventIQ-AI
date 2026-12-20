import React, { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Cpu, Play, TrendingUp, XCircle } from 'lucide-react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DemoBanner, LoadingSkeleton, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';
import { formatPct, titleCase } from '../../utils/cn';

const CHANNELS = [
  ['pressure_differential', 'Filter ΔP (Pa)'],
  ['supply_air_temperature', 'Supply Air Temp (°C)'],
  ['return_air_temperature', 'Return Air Temp (°C)'],
  ['airflow', 'Airflow (CFM)'],
  ['fan_power', 'Fan Power (kW)'],
];

export function ForecastingLabPage() {
  const pushToast = useUIStore((s) => s.pushToast);
  const [selectedAssetId, setSelectedAssetId] = useState('');
  const [horizonHours, setHorizonHours] = useState(72);
  const [ttmChannel, setTtmChannel] = useState('pressure_differential');
  const [ttmHorizon, setTtmHorizon] = useState(48);

  const [replayDataset, setReplayDataset] = useState<'lbnl_sdahu' | 'hvac_fdd_bench'>('lbnl_sdahu');
  const [replayModel, setReplayModel] = useState<'xgboost' | 'random_forest'>('xgboost');
  const [replayClass, setReplayClass] = useState('');

  const { data: assetsData } = useQuery({
    queryKey: ['assets-compact'],
    queryFn: () => apiRequest<{ items: Equipment[] }>('/assets?page_size=100'),
  });
  const { data: modelsData } = useQuery({
    queryKey: ['models'],
    queryFn: () => apiRequest<{ items: any[] }>('/models'),
  });
  const { data: benchData } = useQuery({
    queryKey: ['benchmarks-catalog'],
    queryFn: () => apiRequest<{ benchmarks: any[] }>('/benchmarks/catalog'),
  });

  const assets = assetsData?.items || [];
  const activeAssetId = selectedAssetId || assets[0]?.id || '';
  const activeBench = (benchData?.benchmarks || []).find((b) => b.dataset_key === replayDataset);

  const forecastMut = useMutation({
    mutationFn: () =>
      apiRequest<any>('/forecast/run', {
        method: 'POST',
        body: JSON.stringify({ equipment_id: activeAssetId, horizon_hours: horizonHours }),
      }),
  });

  const ttmMut = useMutation({
    mutationFn: () =>
      apiRequest<any>('/foundation/forecast', {
        method: 'POST',
        body: JSON.stringify({ equipment_id: activeAssetId, channel: ttmChannel, horizon_steps: ttmHorizon }),
      }),
    onSuccess: (res) =>
      pushToast({
        type: 'success',
        title: 'Granite TTM-R2 projection ready',
        message: `Executed zero-shot forecast (${res.horizon_steps} steps) in ${res.latency_ms} ms on CPU PyTorch.`,
      }),
    onError: (e: Error) => pushToast({ type: 'error', title: 'Granite TTM-R2 error', message: e.message }),
  });

  const replayMut = useMutation({
    mutationFn: () =>
      apiRequest<any>('/benchmarks/replay-sample', {
        method: 'POST',
        body: JSON.stringify({
          dataset_key: replayDataset,
          model_family: replayModel,
          target_class: replayClass || undefined,
        }),
      }),
    onError: (e: Error) => pushToast({ type: 'error', title: 'Replay failed', message: e.message }),
  });

  const fc = forecastMut.data;
  const ttm = ttmMut.data;
  const replay = replayMut.data;
  const rfModel = (modelsData?.items || []).find((m) => m.model_family === 'random_forest' && m.is_demo_model);
  const ev = rfModel?.latest_evaluation;

  return (
    <div className="animate-fade-in space-y-6">
      {assets.some((a) => a.is_demo) && <DemoBanner />}

      <PageHeader
        title="Forecasting Lab & Live Benchmark Replay"
        subtitle="Statistical trend baselines with 90% PIs, live IBM Granite TTM-R2 zero-shot projections, honesty gating for RUL, and real unseen-month FDD sample replay."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Forecasting Lab' }]}
      />

      {/* Trend Assessment Controls */}
      <div className="pq-card grid gap-3 p-4 sm:grid-cols-12 sm:items-end">
        <div className="sm:col-span-5">
          <label className="mb-1 block text-xs text-[#9AAAC0]">Equipment Asset</label>
          <select value={activeAssetId} onChange={(e) => setSelectedAssetId(e.target.value)} className="pq-input text-xs">
            {assets.map((a) => <option key={a.id} value={a.id}>{a.asset_code} — {a.name}</option>)}
          </select>
        </div>
        <div className="sm:col-span-4">
          <label className="mb-1 block text-xs text-[#9AAAC0]">Trend Projection Horizon (hours)</label>
          <select value={horizonHours} onChange={(e) => setHorizonHours(Number(e.target.value))} className="pq-input text-xs">
            <option value={24}>24 hours</option>
            <option value={72}>72 hours (3 days)</option>
            <option value={168}>168 hours (7 days)</option>
            <option value={336}>336 hours (14 days)</option>
          </select>
        </div>
        <div className="sm:col-span-3">
          <button onClick={() => forecastMut.mutate()} disabled={forecastMut.isPending || !activeAssetId} className="pq-btn-primary w-full text-xs">
            <TrendingUp className="h-3.5 w-3.5" /> {forecastMut.isPending ? 'Computing...' : 'Run Trend Assessment'}
          </button>
        </div>
      </div>

      {forecastMut.isPending && <LoadingSkeleton rows={4} />}

      {fc && (
        <div className="space-y-5">
          <div className={`rounded-xl border p-4 ${fc.eligible_for_validated_failure_forecast ? 'border-[#23C98A]/40 bg-[#23C98A]/10' : 'border-[#FFB547]/45 bg-[#FFB547]/10'}`}>
            <div className="flex items-start gap-3">
              <AlertTriangle className={`mt-0.5 h-5 w-5 shrink-0 ${fc.eligible_for_validated_failure_forecast ? 'text-[#23C98A]' : 'text-[#FFB547]'}`} />
              <div className="text-xs">
                <div className="text-sm font-bold text-white">{fc.status_message}</div>
                <p className="mt-1 text-[#E5E7EB]">
                  RUL Estimate: <strong className="font-mono">{fc.rul_estimate ?? 'Disabled (Insufficient Evidence)'}</strong> • Calibrated Failure Probability: <strong className="font-mono">{fc.failure_probability ?? 'Disabled (Insufficient Evidence)'}</strong>
                </p>
                <ul className="mt-2 space-y-1 text-[#FDE68A]">
                  {(fc.missing_requirements || []).map((req: string, i: number) => <li key={i}>• {req}</li>)}
                </ul>
              </div>
            </div>
          </div>

          <div className="pq-card p-5">
            <h3 className="mb-1 text-sm font-semibold text-white">Filter Differential Pressure — Historical Trend &amp; 90% OLS Prediction Band</h3>
            <p className="mb-4 text-[11px] text-[#9AAAC0]">Descriptive statistical extrapolation ONLY — NOT a calibrated failure forecast.</p>
            <div className="h-[280px]">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={fc.trend_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                  <XAxis dataKey="label" tick={{ fill: '#9AAAC0', fontSize: 9.5 }} />
                  <YAxis tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                  <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                  <Area type="monotone" dataKey="upper_90" name="Upper 90% PI" stroke="none" fill="#00D5FF" fillOpacity={0.14} />
                  <Area type="monotone" dataKey="lower_90" name="Lower 90% PI" stroke="none" fill="#080D18" fillOpacity={0.85} />
                  <Line type="monotone" dataKey="actual" name="Observed ΔP (Pa)" stroke="#00E0B8" strokeWidth={2.2} dot={false} />
                  <Line type="monotone" dataKey="forecast" name="OLS Baseline Trend" stroke="#00D5FF" strokeDasharray="5 4" strokeWidth={2} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="pq-card overflow-x-auto p-4">
              <h3 className="mb-3 text-sm font-semibold text-white">Sensor Linear Trend Diagnostics</h3>
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#27354A] text-[10px] uppercase text-[#9AAAC0]">
                  <tr><th className="py-2 pr-2">Sensor</th><th className="py-2 pr-2">Slope/Day</th><th className="py-2 pr-2">R²</th><th className="py-2">Direction</th></tr>
                </thead>
                <tbody className="divide-y divide-[#27354A]/50">
                  {(fc.sensor_trends || []).map((t: any) => (
                    <tr key={t.sensor}>
                      <td className="py-2 pr-2 text-white">{titleCase(t.sensor)}</td>
                      <td className="py-2 pr-2 font-mono text-[#00D5FF]">{t.slope_per_day > 0 ? `+${t.slope_per_day}` : t.slope_per_day}</td>
                      <td className="py-2 pr-2 font-mono text-[#9AAAC0]">{t.r_squared}</td>
                      <td className="py-2"><StatusBadge status={t.direction === 'rising' ? 'warning' : t.direction === 'falling' ? 'attention' : 'operational'} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="pq-card p-4">
              <h3 className="mb-3 text-sm font-semibold text-white">Forecasting Model Eligibility Comparison</h3>
              <div className="space-y-2.5 text-xs">
                {(fc.model_comparison || []).map((m: any) => (
                  <div key={m.model} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-white">{m.model}</span>
                      <StatusBadge status={m.status === 'active_exploratory' ? 'active' : 'abstain'} />
                    </div>
                    <p className="mt-1 text-[11px] text-[#9AAAC0]">{m.note}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Live IBM Granite TTM-R2 Zero-Shot Neural Telemetry Forecast */}
      <div className="pq-card border-[#00D5FF]/35 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="flex items-center gap-2 text-base font-semibold text-white">
              <Cpu className="h-4 w-4 text-[#00D5FF]" /> Live IBM Granite TTM-R2 Zero-Shot Telemetry Forecast
            </h3>
            <p className="mt-0.5 text-[11px] text-[#9AAAC0]">
              Runs the real local 805K-parameter <code className="font-mono text-[#00E8BD]">TinyTimeMixerForPrediction</code> checkpoint on CPU PyTorch.
            </p>
          </div>
          {ttm && (
            <span className="rounded border border-[#27354A] bg-[#0A1222] px-2.5 py-1 font-mono text-[10.5px] text-[#00E8BD]">
              {ttm.latency_ms} ms • {ttm.observed_points_used}/512 ctx{ttm.edge_padded_to_512 ? ' (padded)' : ''}
            </span>
          )}
        </div>

        <div className="mb-4 grid gap-3 sm:grid-cols-12 sm:items-end">
          <div className="sm:col-span-5">
            <label className="mb-1 block text-xs text-[#9AAAC0]">Telemetry Channel</label>
            <select value={ttmChannel} onChange={(e) => setTtmChannel(e.target.value)} className="pq-input text-xs">
              {CHANNELS.map(([k, lbl]) => <option key={k} value={k}>{lbl}</option>)}
            </select>
          </div>
          <div className="sm:col-span-4">
            <label className="mb-1 block text-xs text-[#9AAAC0]">Zero-Shot Steps (max 96)</label>
            <select value={ttmHorizon} onChange={(e) => setTtmHorizon(Number(e.target.value))} className="pq-input text-xs">
              <option value={24}>24 steps</option>
              <option value={48}>48 steps</option>
              <option value={96}>96 steps (full TTM head)</option>
            </select>
          </div>
          <div className="sm:col-span-3">
            <button onClick={() => ttmMut.mutate()} disabled={ttmMut.isPending || !activeAssetId} className="pq-btn-primary w-full text-xs">
              <Play className="h-3.5 w-3.5" /> {ttmMut.isPending ? 'Forecasting...' : 'Run Granite TTM-R2'}
            </button>
          </div>
        </div>

        {ttm && (
          <>
            <div className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={ttm.chart_series || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                  <XAxis dataKey="label" tick={{ fill: '#9AAAC0', fontSize: 9.5 }} />
                  <YAxis tick={{ fill: '#9AAAC0', fontSize: 10 }} domain={['auto', 'auto']} />
                  <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                  <Area type="monotone" dataKey="band_upper" name="Heuristic Upper" stroke="none" fill="#00D5FF" fillOpacity={0.14} />
                  <Area type="monotone" dataKey="band_lower" name="Heuristic Lower" stroke="none" fill="#080D18" fillOpacity={0.85} />
                  <Line type="monotone" dataKey="actual" name="Observed History" stroke="#00E8BD" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="predicted" name="Granite TTM-R2" stroke="#00D5FF" strokeDasharray="4 3" strokeWidth={2.2} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3"><TrustNote text={ttm.caveat} /></div>
          </>
        )}
      </div>

      {/* Interactive Live Unseen-Month Real Benchmark Replay */}
      <div className="pq-card border-[#00E8BD]/30 p-5">
        <div className="mb-3">
          <h3 className="text-base font-semibold text-white">Real Benchmark Unseen-Month Live Sample Replay</h3>
          <p className="mt-0.5 text-[11px] text-[#9AAAC0]">
            Draws a real held-out row directly from downloaded LBNL SD-AHU (unseen months 3/6/9/12) or HVAC-FDD-Bench (`test_inputs.parquet`) and scores it live with our trained model.
          </p>
        </div>

        <div className="mb-4 grid gap-3 sm:grid-cols-12 sm:items-end">
          <div className="sm:col-span-3">
            <label className="mb-1 block text-xs text-[#9AAAC0]">Dataset</label>
            <select value={replayDataset} onChange={(e) => { setReplayDataset(e.target.value as any); setReplayClass(''); }} className="pq-input text-xs">
              <option value="lbnl_sdahu">LBNL SD-AHU (64.6k test rows)</option>
              <option value="hvac_fdd_bench">HVAC-FDD-Bench (672 test days)</option>
            </select>
          </div>
          <div className="sm:col-span-3">
            <label className="mb-1 block text-xs text-[#9AAAC0]">Model</label>
            <select value={replayModel} onChange={(e) => setReplayModel(e.target.value as any)} className="pq-input text-xs">
              <option value="xgboost">XGBoost (Real Trained)</option>
              <option value="random_forest">Random Forest (Real Trained)</option>
            </select>
          </div>
          <div className="sm:col-span-3">
            <label className="mb-1 block text-xs text-[#9AAAC0]">Target Fault Class</label>
            <select value={replayClass} onChange={(e) => setReplayClass(e.target.value)} className="pq-input text-xs">
              <option value="">Random Unseen Sample</option>
              {(activeBench?.class_names || []).map((c: string) => <option key={c} value={c}>{titleCase(c)}</option>)}
            </select>
          </div>
          <div className="sm:col-span-3">
            <button onClick={() => replayMut.mutate()} disabled={replayMut.isPending} className="pq-btn-primary w-full text-xs">
              <Play className="h-3.5 w-3.5" /> {replayMut.isPending ? 'Scoring...' : 'Replay Unseen Sample'}
            </button>
          </div>
        </div>

        {replay && (
          <div className="grid gap-4 lg:grid-cols-12">
            <div className="rounded-xl border border-[#27354A] bg-[#0A1222] p-4 text-xs lg:col-span-5 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[#9AAAC0]">Ground Truth vs Prediction</span>
                {replay.correct ? (
                  <span className="inline-flex items-center gap-1 rounded bg-[#23C98A]/15 px-2 py-0.5 text-[11px] font-semibold text-[#23C98A]"><CheckCircle2 className="h-3.5 w-3.5" /> MATCH</span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded bg-[#FF5268]/15 px-2 py-0.5 text-[11px] font-semibold text-[#FF8596]"><XCircle className="h-3.5 w-3.5" /> MISS</span>
                )}
              </div>
              <div className="flex justify-between border-b border-[#27354A]/60 pb-1.5"><span className="text-[#9AAAC0]">True Label</span><span className="font-mono text-white">{titleCase(replay.true_label)}</span></div>
              <div className="flex justify-between border-b border-[#27354A]/60 pb-1.5"><span className="text-[#9AAAC0]">Predicted</span><span className="font-mono text-[#00D5FF]">{titleCase(replay.predicted_label)} ({formatPct(replay.confidence)})</span></div>
              <div className="flex justify-between border-b border-[#27354A]/60 pb-1.5"><span className="text-[#9AAAC0]">Source File</span><span className="font-mono text-[11px] text-[#00E8BD]">{replay.source_file}</span></div>
              <div className="flex justify-between border-b border-[#27354A]/60 pb-1.5"><span className="text-[#9AAAC0]">Timestamp</span><span className="font-mono text-[11px] text-[#C7D3E3]">{replay.sample_timestamp}</span></div>
              <div className="flex justify-between"><span className="text-[#9AAAC0]">CPU Latency</span><span className="font-mono text-white">{replay.latency_ms} ms</span></div>
              <div className="pt-2">
                <div className="mb-1 text-[10px] uppercase text-[#9AAAC0]">Sample Readings</div>
                <div className="flex flex-wrap gap-1.5 font-mono text-[10.5px]">
                  {Object.entries(replay.key_readings || {}).map(([k, v]) => (
                    <span key={k} className="rounded border border-[#27354A] bg-[#151F31] px-2 py-0.5 text-[#C7D3E3]">{k}={String(v)}</span>
                  ))}
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-[#27354A] bg-[#0A1222] p-4 lg:col-span-7">
              <div className="mb-2 text-xs font-semibold text-white">Predicted Class Probabilities</div>
              <div className="h-[220px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={Object.entries(replay.class_probabilities || {}).map(([k, v]) => ({ name: titleCase(k), prob: Number((Number(v) * 100).toFixed(1)) }))}
                    layout="vertical"
                    margin={{ left: 10 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                    <YAxis type="category" dataKey="name" width={160} tick={{ fill: '#C7D3E3', fontSize: 10 }} />
                    <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                    <Bar dataKey="prob" name="Probability %" fill="#00D5FF" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Synthetic Demo Baseline Holdout Scorecard */}
      {ev && (
        <div className="pq-card p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-white">Demo Baseline Scorecard (Synthetic Equipment-Separated Holdout)</h3>
              <p className="text-[11px] text-[#FFB547]">DEMONSTRATION SYNTHETIC HOLDOUT — NOT REAL FIELD ACCURACY. See Trust &amp; Reliability for real LBNL &amp; HVAC-FDD-Bench confusion matrices.</p>
            </div>
            <span className="font-mono text-xs text-[#00D5FF]">{rfModel.version}</span>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
            {[
              ['Precision', ev.precision],
              ['Recall', ev.recall],
              ['F1 Score', ev.f1_score],
              ['ROC-AUC', ev.roc_auc],
              ['PR-AUC', ev.pr_auc],
              ['False Alarm', ev.false_alarm_rate],
              ['Delay (min)', ev.detection_delay_minutes],
              ['Calib. ECE', ev.calibration_error],
            ].map(([lbl, val]) => (
              <div key={String(lbl)} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-2.5 text-center">
                <div className="text-[10px] text-[#9AAAC0]">{lbl}</div>
                <div className="mt-1 font-mono text-base font-bold text-white">{val !== null && val !== undefined ? val : '—'}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
