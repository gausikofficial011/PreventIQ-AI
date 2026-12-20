import React from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, DatabaseZap, Play, ShieldCheck, Wrench } from 'lucide-react';
import {
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  CartesianGrid,
} from 'recharts';
import {
  DemoBanner,
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  StatusBadge,
  TrustNote,
} from '../../components/common/UI';
import { PropagationGraph } from '../../components/intelligence/PropagationGraph';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import { formatDateTime, formatPct, titleCase } from '../../utils/cn';

export function EquipmentIntelligencePage() {
  const { assetId } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['asset-detail', assetId],
    queryFn: () => apiRequest<any>(`/assets/${assetId}`),
    enabled: !!assetId,
  });

  const { data: sensorData } = useQuery({
    queryKey: ['asset-sensors', assetId],
    queryFn: () => apiRequest<any>(`/assets/${assetId}/sensor-data?page_size=60`),
    enabled: !!assetId,
  });

  const runAnalysisMut = useMutation({
    mutationFn: () => apiRequest<any>('/analysis/run', { method: 'POST', body: JSON.stringify({ equipment_id: assetId }) }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['asset-detail', assetId] });
      pushToast({ type: 'success', title: 'Analysis completed', message: `Primary hypothesis: ${titleCase(res.primary_hypothesis)}` });
      navigate(`/app/faults?analysis=${res.analysis_id}`);
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Analysis failed', message: e.message }),
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (error || !data) return <ErrorState message={(error as Error)?.message || 'Equipment not found.'} onRetry={() => refetch()} />;

  const { asset, latest_analysis, latest_validation, anomalies, hypotheses, maintenance_history } = data;
  const health = latest_analysis?.health_assessment || {};
  const comps = health.components || {};
  const readings = (sensorData?.readings || []).map((r: any) => ({
    ...r,
    ts: r.recorded_at ? new Date(r.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '',
  }));

  return (
    <div className="animate-fade-in">
      {asset.is_demo && <DemoBanner label={asset.demo_label} />}

      <PageHeader
        title={`${asset.asset_code} — ${asset.name}`}
        subtitle={`${titleCase(asset.equipment_type)} • ${[asset.building, asset.floor, asset.room_or_zone].filter(Boolean).join(' / ') || 'Location unassigned'}`}
        breadcrumbs={[
          { label: 'Command Center', to: '/app' },
          { label: 'Equipment Registry', to: '/app/equipment' },
          { label: asset.asset_code },
        ]}
        badge={<StatusBadge status={asset.operating_status} />}
        actions={
          <>
            <Link to={`/app/data?equipment=${asset.id}`} className="pq-btn-secondary text-xs">
              <DatabaseZap className="h-3.5 w-3.5" /> Upload Telemetry
            </Link>
            <button onClick={() => runAnalysisMut.mutate()} disabled={runAnalysisMut.isPending} className="pq-btn-primary text-xs">
              <Play className="h-3.5 w-3.5" /> {runAnalysisMut.isPending ? 'Analyzing...' : 'Run Full Analysis'}
            </button>
          </>
        }
      />

      {/* Transparent 4-Dimension Health Breakdown */}
      <div className="pq-card mb-5 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h3 className="text-base font-semibold text-white">Transparent Equipment Health Assessment</h3>
            <p className="font-mono text-[11px] text-[#9AAAC0]">
              {health.formula || 'overall = 0.35*operational + 0.20*data_trust + 0.30*fault_condition + 0.15*maintenance_condition'}
            </p>
          </div>
          <div className="font-mono text-2xl font-bold text-[#00D5FF]">
            {asset.health_score !== null && asset.health_score !== undefined ? `${asset.health_score.toFixed(1)} / 100` : 'No Run'}
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-4">
          {[
            ['Operational Indicators (35%)', comps.operational_health, '#00D5FF'],
            ['Data Trust Score (20%)', comps.data_trust ?? asset.data_trust_score, '#00E0B8'],
            ['Fault Evidence Score (30%)', comps.fault_condition, '#FFB547'],
            ['Maintenance Condition (15%)', comps.maintenance_condition, '#23C98A'],
          ].map(([lbl, val, color]) => (
            <div key={String(lbl)} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-3">
              <div className="text-[11px] text-[#9AAAC0]">{lbl}</div>
              <div className="mt-1 font-mono text-lg font-bold" style={{ color: String(color) }}>
                {val !== null && val !== undefined ? Number(val).toFixed(1) : '—'}
              </div>
              <div className="mt-2 h-1.5 rounded-full bg-[#27354A]">
                <div className="h-1.5 rounded-full" style={{ width: `${Math.min(100, Number(val || 0))}%`, background: String(color) }} />
              </div>
            </div>
          ))}
        </div>
        <div className="mt-3">
          <TrustNote text={health.caveat || 'Heuristic prioritization index ONLY — separate from failure probability or confirmed diagnosis.'} />
        </div>
      </div>

      {/* Live Telemetry Snippet + Asset Specs */}
      <div className="grid gap-4 lg:grid-cols-12 mb-5">
        <div className="pq-card p-4 lg:col-span-8">
          <h3 className="mb-3 text-sm font-semibold text-white">Recent Sensor Telemetry Preview (Filter ΔP &amp; Supply Air Temp)</h3>
          {readings.length === 0 ? (
            <p className="py-10 text-center text-xs text-[#9AAAC0]">No sensor telemetry imported yet. Upload a CSV/XLSX/JSON file in Data Intelligence.</p>
          ) : (
            <div className="h-[230px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={readings}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#223047" />
                  <XAxis dataKey="ts" tick={{ fill: '#9AAAC0', fontSize: 10 }} />
                  <YAxis yAxisId="left" tick={{ fill: '#00D5FF', fontSize: 10 }} />
                  <YAxis yAxisId="right" orientation="right" tick={{ fill: '#00E0B8', fontSize: 10 }} />
                  <Tooltip contentStyle={{ background: '#0E1726', border: '1px solid #27354A', fontSize: '12px' }} />
                  <Line yAxisId="left" type="monotone" dataKey="pressure_differential" name="Filter ΔP (Pa)" stroke="#00D5FF" dot={false} strokeWidth={2} />
                  <Line yAxisId="right" type="monotone" dataKey="supply_air_temperature" name="Supply Air Temp (°C)" stroke="#00E0B8" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="pq-card p-4 lg:col-span-4 space-y-2.5 text-xs">
          <h3 className="text-sm font-semibold text-white mb-2">Asset Identity &amp; Specs</h3>
          {[
            ['Manufacturer', asset.manufacturer],
            ['Model / Serial', [asset.model_number, asset.serial_number].filter(Boolean).join(' / ')],
            ['Rated Capacity', asset.rated_capacity],
            ['Operating Hours', `${asset.operating_hours?.toLocaleString() || 0} h`],
            ['Criticality', titleCase(asset.criticality)],
            ['Maint. Interval', `${asset.maintenance_interval_days} days`],
            ['Data Quality Status', latest_validation?.status ? titleCase(latest_validation.status) : 'Not validated'],
          ].map(([k, v]) => (
            <div key={String(k)} className="flex justify-between gap-2 border-b border-[#27354A]/60 pb-1.5">
              <span className="text-[#9AAAC0]">{k}</span>
              <span className="font-mono text-white text-right">{v || '—'}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Component Dependency Graph */}
      <div className="pq-card p-5 mb-5">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-base font-semibold text-white">Component Dependency &amp; Potential Propagation Graph (NetworkX)</h3>
          <Link to="/app/causal" className="text-xs text-[#00D5FF] hover:underline">Open Full Causal Lab →</Link>
        </div>
        <PropagationGraph
          nodes={latest_analysis?.propagation_payload?.nodes || []}
          edges={latest_analysis?.propagation_payload?.edges || []}
        />
      </div>

      {/* Hypotheses + Anomalies + Maintenance */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="pq-card p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <Activity className="h-4 w-4 text-[#00D5FF]" /> Latest Fault Investigation Hypotheses
          </h3>
          {hypotheses.length === 0 ? (
            <p className="text-xs text-[#9AAAC0]">Run analysis to generate Bayesian &amp; ML hypotheses.</p>
          ) : (
            <div className="space-y-2.5">
              {hypotheses.slice(0, 4).map((h: any) => (
                <div key={h.id} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-white">{h.title}</span>
                    <StatusBadge status={h.evidence_strength} />
                  </div>
                  <div className="mt-1.5 flex gap-4 font-mono text-[11px] text-[#9AAAC0]">
                    <span>Bayesian: <strong className="text-[#00D5FF]">{formatPct(h.bayesian_posterior)}</strong></span>
                    <span>ML Prob: <strong className="text-[#00E0B8]">{formatPct(h.model_probability)}</strong></span>
                  </div>
                  <p className="mt-1 text-[11px] text-[#9AAAC0]">{h.recommended_verification}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="pq-card p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <Wrench className="h-4 w-4 text-[#FFB547]" /> Maintenance History &amp; Recent Anomalies
          </h3>
          <div className="space-y-2 text-xs">
            {maintenance_history.map((m: any) => (
              <div key={m.id} className="flex items-center justify-between rounded-lg border border-[#27354A] bg-[#0F1826] px-3 py-2">
                <div>
                  <span className="font-mono text-[#00D5FF]">{m.task_code}</span> — <span className="text-white">{m.title}</span>
                </div>
                <StatusBadge status={m.status} />
              </div>
            ))}
            {anomalies.slice(0, 4).map((a: any) => (
              <div key={a.id} className="rounded-lg border border-[#27354A]/60 px-3 py-2 text-[11px] text-[#9AAAC0]">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[#FF8596]">{a.method} • Score {a.anomaly_score}</span>
                  <span>{formatDateTime(a.detected_at)}</span>
                </div>
                <div className="mt-0.5 text-[#C7D3E3]">{a.description}</div>
              </div>
            ))}
            {maintenance_history.length === 0 && anomalies.length === 0 && (
              <div className="flex items-center gap-2 text-[#9AAAC0]"><ShieldCheck className="h-4 w-4 text-[#23C98A]" /> No open maintenance actions or anomaly events.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
