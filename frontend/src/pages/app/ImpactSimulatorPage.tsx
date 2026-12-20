import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  Cpu,
  Download,
  History,
  Pause,
  Play,
  RefreshCw,
  Scale,
  Sliders,
  Zap,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { DemoBanner, LoadingSkeleton, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { AhuDigitalTwin } from '../../components/simulation/AhuDigitalTwin';
import { apiDownload, apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import { formatPct, titleCase } from '../../utils/cn';

type TwinTab = 'simulate' | 'fault_inject' | 'replay' | 'calibrate' | 'scenarios';

const DEFAULT_PARAMS = {
  filter_restriction_pct: 62,
  coil_effectiveness_pct: 84,
  valve_opening_pct: 58,
  valve_response_lag_pct: 0,
  fan_speed_pct: 88,
  fan_efficiency_pct: 74,
  outdoor_temp_c: 29,
  return_temp_c: 23.8,
  operating_hours_per_day: 12,
  sensor_bias_c: 0,
  sensor_drift_c: 0,
  damper_oa_pct: 25,
};

export function ImpactSimulatorPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const [selectedTwinId, setSelectedTwinId] = useState('');
  const [selectedCompCode, setSelectedCompCode] = useState<string | null>('FLT-01');
  const [tab, setTab] = useState<TwinTab>('simulate');
  const [quality, setQuality] = useState<'low' | 'medium' | 'high'>('medium');
  const [params, setParams] = useState<Record<string, number>>(DEFAULT_PARAMS);
  const [modeKey, setModeKey] = useState('filter_restriction');
  const [injMode, setInjMode] = useState('filter_restriction');
  const [injSeverity, setInjSeverity] = useState(0.75);
  const [replayIdx, setReplayIdx] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  const { data: twinsList, isLoading: listLoading } = useQuery({
    queryKey: ['twins-list'],
    queryFn: () => apiRequest<{ items: any[] }>('/twins'),
  });

  const activeTwinId = selectedTwinId || twinsList?.items?.[0]?.id || '';

  const { data: twin, isLoading: twinLoading, refetch: refetchTwin } = useQuery({
    queryKey: ['twin-detail', activeTwinId],
    queryFn: () => apiRequest<any>(`/twins/${activeTwinId}`),
    enabled: !!activeTwinId,
  });

  const { data: history } = useQuery({
    queryKey: ['twin-history', activeTwinId],
    queryFn: () => apiRequest<{ frames: any[]; count: number }>(`/twins/${activeTwinId}/history?limit=120`),
    enabled: !!activeTwinId && tab === 'replay',
  });

  const simMut = useMutation({
    mutationFn: (body: { mode_key: string; overrides: Record<string, number> }) =>
      apiRequest<any>(`/twins/${activeTwinId}/simulate`, { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: () => {
      refetchTwin();
      qc.invalidateQueries({ queryKey: ['twin-detail', activeTwinId] });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Simulation failed', message: e.message }),
  });

  const syncMut = useMutation({
    mutationFn: () => apiRequest<any>(`/twins/${activeTwinId}/sync`, { method: 'POST' }),
    onSuccess: (res) => {
      refetchTwin();
      pushToast({ type: res.synced ? 'success' : 'warning', title: res.synced ? 'Twin synchronized' : 'No stored readings', message: res.synced ? `Synced mode: ${res.twin_mode}` : res.reason });
    },
  });

  const injectMut = useMutation({
    mutationFn: () =>
      apiRequest<any>(`/twins/${activeTwinId}/fault-injection`, {
        method: 'POST',
        body: JSON.stringify({ fault_mode: injMode, severity: injSeverity, samples: 160, run_ai_pipeline: true }),
      }),
    onSuccess: (res) => {
      refetchTwin();
      qc.invalidateQueries({ queryKey: ['analysis-runs'] });
      pushToast({
        type: 'success',
        title: 'Fault injected & analyzed by AI',
        message: `Detected ${res.ai_pipeline_result?.anomaly_count || 0} anomaly events → ${titleCase(res.ai_pipeline_result?.primary_hypothesis)}`,
      });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Fault injection failed', message: e.message }),
  });

  const calMut = useMutation({
    mutationFn: () => apiRequest<any>(`/twins/${activeTwinId}/calibrate`, { method: 'POST', body: JSON.stringify({ parameters: params }) }),
    onError: (e: Error) => pushToast({ type: 'error', title: 'Calibration error', message: e.message }),
  });

  const scenMut = useMutation({
    mutationFn: () =>
      apiRequest<any>(`/twins/${activeTwinId}/scenarios`, {
        method: 'POST',
        body: JSON.stringify({ name: `Counterfactual (${modeKey})`, parameters: params }),
      }),
    onError: (e: Error) => pushToast({ type: 'error', title: 'Scenario comparison failed', message: e.message }),
  });

  // Historical Replay playback timer
  const frames = history?.frames || [];
  useEffect(() => {
    if (!isPlaying || frames.length === 0) return;
    const id = setInterval(() => setReplayIdx((i) => (i + 1) % frames.length), 650);
    return () => clearInterval(id);
  }, [isPlaying, frames.length]);

  const handleReportDownload = async () => {
    try {
      const r = await apiRequest<any>(`/twins/${activeTwinId}/report?export_format=pdf`);
      await apiDownload(`/reports/${r.report_id}/download`, `${r.report_code}.pdf`);
      pushToast({ type: 'success', title: 'Digital Twin PDF exported', message: r.report_code });
    } catch (e: any) {
      pushToast({ type: 'error', title: 'Export failed', message: e.message });
    }
  };

  if (listLoading) return <LoadingSkeleton rows={5} />;

  const activeSimOut = simMut.data?.simulated_outputs || twin?.current_state || {};
  const replayFrame = frames[replayIdx] || null;
  const selectedComp = (twin?.components || []).find((c: any) => c.component_code === selectedCompCode) || null;
  const baseOut = simMut.data?.baseline_outputs || {};
  const deltaOut = simMut.data?.delta_outputs || {};

  const compareData = [
    { metric: 'Filter ΔP (Pa)', Baseline: baseOut.filter_dp_pa || 128, Simulated: activeSimOut.filter_dp_pa || 128 },
    { metric: 'Airflow ÷50', Baseline: (baseOut.airflow_cfm || 9800) / 50, Simulated: (activeSimOut.airflow_cfm || 9800) / 50 },
    { metric: 'Fan kW ×10', Baseline: (baseOut.fan_power_kw || 10) * 10, Simulated: (activeSimOut.fan_power_kw || 10) * 10 },
    { metric: 'Cooling kW', Baseline: baseOut.sensible_cooling_kw || 40, Simulated: activeSimOut.sensible_cooling_kw || 40 },
  ];

  return (
    <div className="animate-fade-in space-y-5">
      <DemoBanner label="14-LAYER DIGITAL TWIN LAB — SIMULATED ESTIMATES ARE NOT CFD OR GUARANTEED FIELD SAVINGS" />

      <PageHeader
        title="Digital Twin Lab & Simulation Workbench"
        subtitle="Component-aware 3D AHU reconstruction, raycasted inspection, sensor synchronization, Modes A–H physics, Fault Injection → AI Pipeline, Historical Replay, and Calibration."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Digital Twin Lab' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select value={activeTwinId} onChange={(e) => setSelectedTwinId(e.target.value)} className="pq-input w-56 py-1.5 text-xs">
              {(twinsList?.items || []).map((t) => (
                <option key={t.id} value={t.id}>{t.asset_code} — {t.name.slice(0, 26)}</option>
              ))}
            </select>
            <select value={quality} onChange={(e) => setQuality(e.target.value as any)} className="pq-input w-28 py-1.5 text-xs">
              <option value="low">Perf: Low</option>
              <option value="medium">Perf: Med</option>
              <option value="high">Perf: High</option>
            </select>
            <button onClick={() => syncMut.mutate()} disabled={syncMut.isPending} className="pq-btn-secondary py-1.5 text-xs">
              <RefreshCw className="h-3.5 w-3.5" /> Sync Telemetry
            </button>
            <button onClick={handleReportDownload} className="pq-btn-primary py-1.5 text-xs">
              <Download className="h-3.5 w-3.5" /> Twin PDF
            </button>
          </div>
        }
      />

      {twinLoading || !twin ? <LoadingSkeleton rows={4} /> : (
        <>
          {/* 3D Canvas + Click-to-Inspect Component Panel */}
          <div className="grid gap-4 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <AhuDigitalTwin
                components={twin.components || []}
                sensorMarkers={twin.sensor_mappings || []}
                selectedCode={selectedCompCode}
                onSelectComponent={setSelectedCompCode}
                filterRestrictionPct={params.filter_restriction_pct}
                coilEffectivenessPct={params.coil_effectiveness_pct}
                valveLagPct={params.valve_response_lag_pct}
                fanSpeedPct={params.fan_speed_pct}
                airflowCfm={replayFrame?.airflow ?? activeSimOut.airflow_cfm ?? 9800}
                dpPa={replayFrame?.pressure_differential ?? activeSimOut.filter_dp_pa ?? 128}
                satTempC={replayFrame?.supply_air_temperature ?? activeSimOut.measured_supply_air_temp_c ?? 14.0}
                mixedTempC={activeSimOut.mixed_air_temp_c ?? 24.4}
                fanPowerKw={replayFrame?.fan_power ?? activeSimOut.fan_power_kw ?? 11.2}
                quality={quality}
                twinMode={tab === 'replay' ? 'historical_replay' : twin.twin_mode || 'simulation'}
              />
            </div>

            {/* Component Information Panel */}
            <div className="pq-card p-4 lg:col-span-4 flex flex-col max-h-[520px] overflow-y-auto">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-white"><Cpu className="h-4 w-4 text-[#00D5FF]" /> Component Inspector</h3>
                <span className="font-mono text-[10px] text-[#00E8BD]">{(twin.components || []).length} Parts</span>
              </div>

              <div className="mb-3 flex flex-wrap gap-1">
                {(twin.components || []).slice(0, 9).map((c: any) => (
                  <button
                    key={c.component_code}
                    onClick={() => setSelectedCompCode(c.component_code)}
                    className={`rounded border px-2 py-0.5 font-mono text-[10px] transition ${selectedCompCode === c.component_code ? 'border-[#00D5FF] bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] text-[#8EA3BF] hover:text-white'}`}
                  >
                    {c.component_code.replace('-01', '')}
                  </button>
                ))}
              </div>

              {selectedComp ? (
                <div className="space-y-2.5 text-xs">
                  <div className="rounded-lg border border-[#27354A] bg-[#0A1222] p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-[#00D5FF]">{selectedComp.component_code}</span>
                      <StatusBadge status={selectedComp.condition_score >= 78 ? 'operational' : selectedComp.condition_score >= 55 ? 'attention' : 'critical'} />
                    </div>
                    <div className="mt-1 text-sm font-semibold text-white">{selectedComp.name}</div>
                    <p className="mt-1 text-[11px] text-[#9AAAC0]">{selectedComp.description}</p>
                  </div>
                  {[
                    ['Condition Index', `${Number(selectedComp.condition_score || 0).toFixed(1)} / 100`],
                    ['Manufacturer', selectedComp.manufacturer || '—'],
                    ['Model', selectedComp.model_number || '—'],
                    ['Operating Hours', `${Number(selectedComp.operating_hours || 0).toLocaleString()} h`],
                    ['Depends On', (selectedComp.depends_on || []).join(', ') || 'None (upstream)'],
                    ['Mapped Sensors', (selectedComp.connected_sensors || []).join(', ') || 'None'],
                  ].map(([k, v]) => (
                    <div key={String(k)} className="flex justify-between gap-2 border-b border-[#27354A]/60 pb-1.5">
                      <span className="text-[#7D93AF]">{k}</span>
                      <span className="font-mono text-white text-right text-[11px]">{v}</span>
                    </div>
                  ))}
                  {twin.latest_measured && (selectedComp.connected_sensors || []).some((s: string) => twin.latest_measured[s] !== undefined && twin.latest_measured[s] !== null) && (
                    <div className="rounded-lg border border-[#00E8BD]/30 bg-[#00E8BD]/10 p-2.5 text-[11px]">
                      <div className="font-semibold text-[#00E8BD] mb-1">Latest Stored Reading Overlay</div>
                      {(selectedComp.connected_sensors || []).map((s: string) =>
                        twin.latest_measured[s] !== undefined && twin.latest_measured[s] !== null ? (
                          <div key={s} className="flex justify-between font-mono text-white"><span>{s}</span><span>{Number(twin.latest_measured[s]).toFixed(2)}</span></div>
                        ) : null,
                      )}
                    </div>
                  )}
                  {(twin.latest_hypotheses || []).length > 0 && (
                    <div className="rounded-lg border border-[#27354A] bg-[#0B1220] p-2.5 text-[11px]">
                      <div className="font-semibold text-white mb-1">Linked Asset Hypotheses</div>
                      {twin.latest_hypotheses.slice(0, 2).map((h: any) => (
                        <div key={h.fault_category} className="flex justify-between text-[#C7D3E3]">
                          <span className="truncate">{h.title}</span>
                          <span className="font-mono text-[#00D5FF]">{formatPct(h.bayesian_posterior)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-xs text-[#9AAAC0]">Click any component in the 3D scene or chip above to inspect its DB record, sensors, and linked hypotheses.</p>
              )}
            </div>
          </div>

          {/* Workbench Tabs */}
          <div className="flex flex-wrap gap-2">
            {[
              ['simulate', Sliders, 'Modes A–H Simulation'],
              ['fault_inject', Zap, 'Fault Injection → AI'],
              ['replay', History, 'Historical Replay'],
              ['calibrate', Scale, 'Calibration'],
              ['scenarios', Activity, 'Counterfactual Compare'],
            ].map(([key, Icon, label]) => {
              const I = Icon as React.ComponentType<{ className?: string }>;
              return (
                <button
                  key={String(key)}
                  onClick={() => setTab(key as TwinTab)}
                  className={`flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-medium transition ${tab === key ? 'border-[#00D5FF] bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] bg-[#151F31] text-[#9AAAC0] hover:text-white'}`}
                >
                  <I className="h-3.5 w-3.5" /> {label as string}
                </button>
              );
            })}
          </div>

          {/* TAB 1: MODES A–H */}
          {tab === 'simulate' && (
            <div className="grid gap-4 lg:grid-cols-12">
              <div className="pq-card p-5 lg:col-span-5 space-y-3">
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {(twin.simulation_modes || []).map((m: any) => (
                    <button
                      key={m.key}
                      onClick={() => {
                        setModeKey(m.key);
                        setParams({ ...m.params });
                        simMut.mutate({ mode_key: m.key, overrides: m.params });
                      }}
                      className={`rounded border px-2 py-1 text-[10.5px] transition ${modeKey === m.key ? 'border-[#00D5FF] bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] text-[#9AAAC0]'}`}
                    >
                      {m.mode_code}: {m.name}
                    </button>
                  ))}
                </div>
                {[
                  ['filter_restriction_pct', 'Filter Restriction', '%', 0, 90, 1],
                  ['coil_effectiveness_pct', 'Coil Effectiveness', '%', 20, 92, 1],
                  ['valve_opening_pct', 'Valve Command', '%', 0, 100, 1],
                  ['valve_response_lag_pct', 'Valve Lag / Stuck', '%', 0, 90, 1],
                  ['fan_speed_pct', 'Fan VFD Speed', '%', 35, 110, 1],
                  ['fan_efficiency_pct', 'Fan Efficiency', '%', 25, 88, 1],
                  ['outdoor_temp_c', 'Outdoor Temp', '°C', -5, 46, 0.5],
                  ['sensor_bias_c', 'SAT Sensor Bias', '°C', -6, 10, 0.2],
                ].map(([k, lbl, u, min, max, st]) => (
                  <div key={String(k)}>
                    <div className="flex justify-between text-[11px] mb-0.5"><span className="text-[#9AAAC0]">{lbl}</span><span className="font-mono text-[#00D5FF]">{params[String(k)] ?? 0} {u}</span></div>
                    <input type="range" min={Number(min)} max={Number(max)} step={Number(st)} value={params[String(k)] ?? 0} onChange={(e) => setParams({ ...params, [String(k)]: Number(e.target.value) })} className="w-full accent-[#00D5FF]" />
                  </div>
                ))}
                <button onClick={() => simMut.mutate({ mode_key: modeKey, overrides: params })} disabled={simMut.isPending} className="pq-btn-primary w-full text-xs">
                  <Play className="h-3.5 w-3.5" /> {simMut.isPending ? 'Solving...' : 'Run & Persist Simulation'}
                </button>
              </div>
              <div className="pq-card p-5 lg:col-span-7 space-y-4">
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                  {[
                    ['Filter ΔP', `${activeSimOut.filter_dp_pa ?? 128} Pa`, `Δ ${deltaOut.filter_dp_pa ?? 0}`],
                    ['Total Static', `${activeSimOut.total_static_pa ?? 340} Pa`, `Δ ${deltaOut.total_static_pa ?? 0}`],
                    ['Airflow', `${activeSimOut.airflow_cfm ?? 9800} CFM`, `Δ ${deltaOut.airflow_cfm ?? 0}`],
                    ['Fan Power', `${activeSimOut.fan_power_kw ?? 11.2} kW`, `Δ ${deltaOut.fan_power_kw ?? 0}`],
                    ['True vs Meas SAT', `${activeSimOut.true_supply_air_temp_c ?? 14}° / ${activeSimOut.measured_supply_air_temp_c ?? 14}°C`, `Cooling ${activeSimOut.sensible_cooling_kw ?? 40} kW`],
                    ['Est. Monthly $ / CO₂', `$${activeSimOut.monthly_energy_cost_usd ?? 0}`, `${activeSimOut.monthly_co2_kg ?? 0} kg`],
                  ].map(([l, m, s]) => (
                    <div key={String(l)} className="rounded-lg border border-[#27354A] bg-[#0A1222] p-3">
                      <div className="text-[10px] text-[#7D93AF] uppercase">{l}</div>
                      <div className="mt-1 font-mono text-sm font-bold text-white">{m}</div>
                      <div className="font-mono text-[10px] text-[#00E8BD]">{s}</div>
                    </div>
                  ))}
                </div>
                <div className="h-[220px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={compareData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(45,64,92,0.45)" />
                      <XAxis dataKey="metric" tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                      <YAxis tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                      <Tooltip contentStyle={{ background: '#0B1220', border: '1px solid #27354A', fontSize: '12px' }} />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Bar dataKey="Baseline" fill="#00E8BD" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="Simulated" fill="#00D5FF" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <TrustNote text="Lumped-parameter steady-state physics proxy — NOT CFD. Simulated Mode H recovery does NOT guarantee physical post-repair savings." />
              </div>
            </div>
          )}

          {/* TAB 2: FAULT INJECTION LAB (JOURNEY D) */}
          {tab === 'fault_inject' && (
            <div className="pq-card p-5 space-y-4">
              <h3 className="text-sm font-bold text-white">Controlled Fault Injection → Live AI Anomaly &amp; Fault Investigation (Journey D)</h3>
              <div className="grid gap-3 sm:grid-cols-4 sm:items-end">
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs text-[#9AAAC0]">Fault Scenario to Inject</label>
                  <select value={injMode} onChange={(e) => setInjMode(e.target.value)} className="pq-input text-xs">
                    <option value="filter_restriction">Gradual Filter Restriction</option>
                    <option value="cooling_coil_degradation">Cooling-Coil Degradation</option>
                    <option value="valve_malfunction">Valve Lag / Stuck Actuator</option>
                    <option value="fan_degradation">Fan Efficiency Degradation</option>
                    <option value="sensor_fault">Temperature Sensor Bias / Drift</option>
                    <option value="combined_fault">Multiple Simultaneous Faults</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs text-[#9AAAC0]">Severity ({Math.round(injSeverity * 100)}%)</label>
                  <input type="range" min={0.2} max={1} step={0.05} value={injSeverity} onChange={(e) => setInjSeverity(Number(e.target.value))} className="w-full accent-[#FF5268]" />
                </div>
                <button onClick={() => injectMut.mutate()} disabled={injectMut.isPending} className="pq-btn-primary text-xs">
                  <Zap className="h-3.5 w-3.5" /> {injectMut.isPending ? 'Injecting...' : 'Inject & Run AI Pipeline'}
                </button>
              </div>
              {injectMut.data?.ai_pipeline_result && (
                <div className="rounded-xl border border-[#00D5FF]/35 bg-[#0A1222] p-4 text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-white">AI Pipeline Result (SYNTHETIC DATA — NOT REAL MEASUREMENTS)</span>
                    <Link to={`/app/faults?analysis=${injectMut.data.ai_pipeline_result.analysis_id}`} className="text-[#00D5FF] hover:underline">Open Full SHAP &amp; Bayesian Report →</Link>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono">
                    <div>Anomalies: <strong className="text-[#FF8797]">{injectMut.data.ai_pipeline_result.anomaly_count}</strong></div>
                    <div>Primary: <strong className="text-[#00D5FF]">{titleCase(injectMut.data.ai_pipeline_result.primary_hypothesis)}</strong></div>
                    <div>Trust: <strong className="text-[#00E8BD]">{injectMut.data.ai_pipeline_result.data_trust_score}/100</strong></div>
                    <div>Health: <strong className="text-white">{injectMut.data.ai_pipeline_result.health_score}/100</strong></div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: HISTORICAL REPLAY */}
          {tab === 'replay' && (
            <div className="pq-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-sm font-bold text-white">Historical Twin Telemetry Replay ({frames.length} stored frames)</h3>
                <div className="flex items-center gap-2">
                  <button onClick={() => setIsPlaying((v) => !v)} disabled={frames.length === 0} className="pq-btn-primary py-1.5 text-xs">
                    {isPlaying ? <><Pause className="h-3.5 w-3.5" /> Pause</> : <><Play className="h-3.5 w-3.5" /> Play Replay</>}
                  </button>
                </div>
              </div>
              {frames.length === 0 ? (
                <p className="text-xs text-[#9AAAC0]">No historical readings stored yet for this twin.</p>
              ) : (
                <>
                  <input type="range" min={0} max={Math.max(0, frames.length - 1)} value={replayIdx} onChange={(e) => setReplayIdx(Number(e.target.value))} className="w-full accent-[#00D5FF]" />
                  {replayFrame && (
                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 font-mono text-xs">
                      <div className="rounded-lg border border-[#27354A] bg-[#0A1222] p-2.5"><div className="text-[10px] text-[#7D93AF]">Timestamp</div><div className="text-white text-[11px]">{replayFrame.recorded_at?.slice(0, 16).replace('T', ' ')}</div></div>
                      <div className="rounded-lg border border-[#27354A] bg-[#0A1222] p-2.5"><div className="text-[10px] text-[#7D93AF]">Filter ΔP</div><div className="text-[#00D5FF]">{replayFrame.pressure_differential} Pa</div></div>
                      <div className="rounded-lg border border-[#27354A] bg-[#0A1222] p-2.5"><div className="text-[10px] text-[#7D93AF]">Airflow</div><div className="text-[#00E8BD]">{replayFrame.airflow} CFM</div></div>
                      <div className="rounded-lg border border-[#27354A] bg-[#0A1222] p-2.5"><div className="text-[10px] text-[#7D93AF]">SAT / RAT</div><div className="text-white">{replayFrame.supply_air_temperature} / {replayFrame.return_air_temperature}°C</div></div>
                      <div className="rounded-lg border border-[#27354A] bg-[#0A1222] p-2.5"><div className="text-[10px] text-[#7D93AF]">Valve C/R</div><div className="text-[#FFC86E]">{replayFrame.valve_command}% / {replayFrame.valve_response}%</div></div>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* TAB 4: CALIBRATION */}
          {tab === 'calibrate' && (
            <div className="pq-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-bold text-white">Digital Twin Calibration (Measured vs Simulated)</h3>
                  <p className="text-xs text-[#9AAAC0]">Computes absolute and relative error (%) comparing latest stored readings against current physics parameters.</p>
                </div>
                <button onClick={() => calMut.mutate()} disabled={calMut.isPending} className="pq-btn-primary text-xs">
                  <Scale className="h-3.5 w-3.5" /> Run Calibration Check
                </button>
              </div>
              {calMut.data && (
                <>
                  <div className="flex items-center gap-3 text-xs">
                    <span>Mean Relative Error (MAPE): <strong className="font-mono text-[#00D5FF]">{calMut.data.mean_relative_error_pct ?? '—'}%</strong></span>
                    <StatusBadge status={calMut.data.calibration_status === 'aligned_within_10pct' ? 'passed' : 'warning'} />
                  </div>
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[#27354A] text-[10px] uppercase text-[#9AAAC0]"><tr><th className="py-2">Metric</th><th className="py-2">Measured</th><th className="py-2">Simulated</th><th className="py-2">Abs Err</th><th className="py-2">Rel Err %</th></tr></thead>
                    <tbody className="divide-y divide-[#27354A]/50 font-mono">
                      {(calMut.data.comparisons || []).map((c: any) => (
                        <tr key={c.metric}><td className="py-2 font-sans text-white">{titleCase(c.metric)}</td><td className="py-2">{c.measured} {c.unit}</td><td className="py-2 text-[#00D5FF]">{c.simulated} {c.unit}</td><td className="py-2">{c.absolute_error}</td><td className="py-2 text-[#FFC86E]">{c.relative_error_pct}%</td></tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
            </div>
          )}

          {/* TAB 5: COUNTERFACTUAL SCENARIOS */}
          {tab === 'scenarios' && (
            <div className="pq-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-white">Counterfactual Recovery &amp; Maintenance Comparison</h3>
                <button onClick={() => scenMut.mutate()} disabled={scenMut.isPending} className="pq-btn-primary text-xs">Generate &amp; Save Comparison</button>
              </div>
              {scenMut.data && (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[700px] text-left text-xs">
                    <thead className="border-b border-[#27354A] text-[10px] uppercase text-[#9AAAC0]"><tr><th className="py-2">Scenario</th><th className="py-2">Est. Cost</th><th className="py-2">Downtime</th><th className="py-2">ΔP (Pa)</th><th className="py-2">Airflow</th><th className="py-2">Energy Δ/mo</th><th className="py-2">CO₂ Δ/mo</th></tr></thead>
                    <tbody className="divide-y divide-[#27354A]/50 font-mono">
                      {(scenMut.data.scenarios || []).map((s: any) => (
                        <tr key={s.key}>
                          <td className="py-2 font-sans font-medium text-white">{s.name}</td>
                          <td className="py-2">${s.estimated_cost_usd}</td>
                          <td className="py-2">{s.estimated_downtime_hours}h</td>
                          <td className="py-2 text-[#00D5FF]">{s.filter_dp_pa}</td>
                          <td className="py-2 text-[#00E8BD]">{s.airflow_cfm}</td>
                          <td className="py-2 text-[#23C98A]">{s.monthly_energy_delta_usd > 0 ? '+' : ''}${s.monthly_energy_delta_usd}</td>
                          <td className="py-2">{s.monthly_co2_delta_kg} kg</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
