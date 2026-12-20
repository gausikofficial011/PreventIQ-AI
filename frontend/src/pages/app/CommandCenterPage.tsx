import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Box,
  CheckCircle2,
  Cpu,
  DatabaseZap,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  DemoBanner,
  EmptyState,
  ErrorState,
  HealthRing,
  LoadingSkeleton,
  MetricCard,
  PageHeader,
  StatusBadge,
} from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { formatDateTime, titleCase } from '../../utils/cn';

const TOOLTIP_STYLE = {
  backgroundColor: 'rgba(10, 17, 31, 0.96)',
  border: '1px solid rgba(0, 213, 255, 0.35)',
  borderRadius: '10px',
  fontSize: '12px',
  color: '#F4F7FC',
  boxShadow: '0 12px 28px rgba(0,0,0,0.65)',
};

export function CommandCenterPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard-overview'],
    queryFn: () => apiRequest<any>('/dashboard/overview'),
  });

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Command Center" subtitle="Real-time operational overview computed from stored records." />
        <LoadingSkeleton rows={6} />
      </div>
    );
  }
  if (error) {
    return <ErrorState message={(error as Error).message} onRetry={() => refetch()} />;
  }

  const k = data.kpis;
  const c = data.charts;

  const assetScores = (c.equipment_comparison || [])
    .map((x: any) => x.health_score)
    .filter((v: any) => typeof v === 'number');
  const avgHealth = assetScores.length
    ? assetScores.reduce((a: number, b: number) => a + b, 0) / assetScores.length
    : 0;
  const trustScores = (c.equipment_comparison || [])
    .map((x: any) => x.data_trust)
    .filter((v: any) => typeof v === 'number');
  const avgTrust = trustScores.length
    ? trustScores.reduce((a: number, b: number) => a + b, 0) / trustScores.length
    : 0;
  const riskSpark = (c.risk_trend || []).map((r: any) => r.anomaly_rate_pct);
  const trustSpark = (c.risk_trend || []).map((r: any) => r.trust_score);

  return (
    <div className="animate-fade-in">
      {data.has_demo_data && <DemoBanner label={data.demo_banner} />}

      <PageHeader
        title="Command Center"
        subtitle="Equipment health, sensor trust, anomaly surveillance, and preventive actions calculated exclusively from stored database records."
        breadcrumbs={[{ label: 'PREVENTIQ AI', to: '/app' }, { label: 'Command Center' }]}
        actions={
          <>
            <Link to="/app/simulator" className="pq-btn-secondary text-xs">
              <Box className="h-3.5 w-3.5 text-[#00E8BD]" /> 3D Digital Twin
            </Link>
            <Link to="/app/data" className="pq-btn-secondary text-xs">
              <DatabaseZap className="h-3.5 w-3.5 text-[#00D5FF]" /> Upload Data
            </Link>
            <Link to="/app/faults" className="pq-btn-primary text-xs">
              <Activity className="h-3.5 w-3.5" /> Run Fault Analysis
            </Link>
          </>
        }
      />

      {/* Executive Mission Control Banner */}
      {k.total_equipment > 0 && (
        <div className="pq-glass mb-5 overflow-hidden p-5">
          <div className="pointer-events-none absolute inset-x-0 top-0 h-[1.5px] overflow-hidden">
            <div className="animate-scan h-full w-1/3 bg-gradient-to-r from-transparent via-[#00D5FF] to-transparent" />
          </div>
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-wrap items-center gap-6">
              <HealthRing
                value={avgHealth}
                size={88}
                stroke={7}
                color={avgHealth >= 78 ? '#23C98A' : avgHealth >= 58 ? '#FFB547' : '#FF5268'}
                label="FLEET"
              />
              <HealthRing
                value={avgTrust}
                size={88}
                stroke={7}
                color="#00D5FF"
                label="TRUST"
              />
              <div>
                <div className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-[0.16em] text-[#00E8BD]">
                  <Sparkles className="h-3 w-3" /> Live Fleet Telemetry Summary
                </div>
                <h2 className="mt-1 text-lg font-bold text-white">
                  {k.critical_equipment > 0
                    ? `${k.critical_equipment} critical asset requires immediate engineering review`
                    : k.attention_equipment > 0
                    ? `${k.attention_equipment} asset(s) flagged for preventive investigation`
                    : 'All monitored assets operating inside nominal range'}
                </h2>
                <p className="mt-1 text-xs text-[#9AAAC0]">
                  Composite indices computed directly from {k.analyses_performed} analysis run(s). Human verification required prior to maintenance dispatch.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Link to="/app/causal" className="pq-btn-secondary py-2 text-xs">Explore Causal Graph</Link>
              <Link to="/app/planner" className="pq-btn-primary py-2 text-xs">Optimize Schedule</Link>
            </div>
          </div>
        </div>
      )}

      {/* 8 KPI Cards with subtle sparklines */}
      <div className="grid grid-cols-2 gap-3.5 md:grid-cols-4">
        <MetricCard label="Total Registered Equipment" value={k.total_equipment} icon={Cpu} accent="cyan" />
        <MetricCard label="Healthy Equipment" value={k.healthy_equipment} icon={CheckCircle2} accent="green" />
        <MetricCard label="Requiring Attention" value={k.attention_equipment} icon={AlertTriangle} accent="amber" />
        <MetricCard label="Critical Equipment" value={k.critical_equipment} icon={ShieldAlert} accent="red" />
        <MetricCard label="Analyses Performed" value={k.analyses_performed} icon={Activity} accent="blue" sparkline={riskSpark} sublabel="Multi-stage runs" />
        <MetricCard label="Open Maintenance Actions" value={k.open_maintenance_actions} icon={Wrench} accent="teal" sublabel="Pending / scheduled" />
        <MetricCard label="Verified Faults" value={k.verified_faults} icon={ShieldCheck} accent="green" sublabel="Supervisor-verified" />
        <MetricCard label="Data Quality Alerts" value={k.data_quality_alerts} icon={DatabaseZap} accent="amber" sparkline={trustSpark} sublabel="Warnings or abstains" />
      </div>

      {k.total_equipment === 0 ? (
        <div className="mt-6">
          <EmptyState
            icon={Cpu}
            title="No equipment registered yet"
            description="Register your first HVAC asset or load the clearly labeled Demonstration Workspace in Settings."
            action={<Link to="/app/equipment" className="pq-btn-primary text-xs">Register Equipment</Link>}
          />
        </div>
      ) : (
        <>
          {/* Row 1 Charts */}
          <div className="mt-6 grid gap-4 lg:grid-cols-3">
            <div className="pq-card p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Equipment Health Distribution</h3>
              <div className="h-[220px]">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={c.health_distribution} dataKey="value" nameKey="name" innerRadius={56} outerRadius={84} paddingAngle={4} stroke="none">
                      {c.health_distribution.map((entry: any, i: number) => (
                        <Cell key={i} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 flex flex-wrap justify-center gap-3 text-[11px] text-[#9AAAC0]">
                {c.health_distribution.map((d: any) => (
                  <span key={d.name} className="flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm" style={{ background: d.color }} />
                    {d.name}: <strong className="font-mono text-white">{d.value}</strong>
                  </span>
                ))}
              </div>
            </div>

            <div className="pq-card p-5 lg:col-span-2">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">Anomaly Rate &amp; Data Trust Trend</h3>
                <span className="font-mono text-[10px] text-[#00D5FF]">ACROSS RUNS</span>
              </div>
              <div className="h-[245px]">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={c.risk_trend}>
                    <defs>
                      <linearGradient id="anomFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#FF5268" stopOpacity={0.38} />
                        <stop offset="95%" stopColor="#FF5268" stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id="trustFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#00D5FF" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#00D5FF" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(45,64,92,0.45)" />
                    <XAxis dataKey="label" tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Area type="monotone" dataKey="anomaly_rate_pct" name="Anomaly Rate (%)" stroke="#FF5268" fill="url(#anomFill)" strokeWidth={2.2} activeDot={{ r: 5 }} />
                    <Area type="monotone" dataKey="trust_score" name="Data Trust (/100)" stroke="#00D5FF" fill="url(#trustFill)" strokeWidth={2.2} activeDot={{ r: 5 }} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Row 2 Charts */}
          <div className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            <div className="pq-card p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Anomaly Detection Timeline</h3>
              <div className="h-[210px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.anomaly_timeline}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(45,64,92,0.45)" />
                    <XAxis dataKey="date" tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="anomalies" name="Events" fill="#00D5FF" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="pq-card p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Suspected Fault Category Distribution</h3>
              <div className="h-[210px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.fault_distribution} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(45,64,92,0.45)" />
                    <XAxis type="number" tick={{ fill: '#8EA3BF', fontSize: 10 }} allowDecimals={false} />
                    <YAxis type="category" dataKey="category" width={118} tick={{ fill: '#C7D3E3', fontSize: 10 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="count" name="Assets" fill="#00E8BD" radius={[0, 5, 5, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="pq-card p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Sensor Data Quality Overview</h3>
              <div className="h-[210px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.data_quality_overview}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(45,64,92,0.45)" />
                    <XAxis dataKey="dimension" tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="score" name="Score (/100)" fill="#3578FF" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Row 3 Charts */}
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <div className="pq-card p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Equipment Performance Comparison</h3>
              <div className="h-[225px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.equipment_comparison}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(45,64,92,0.45)" />
                    <XAxis dataKey="asset_code" tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="health_score" name="Health Index" fill="#23C98A" radius={[5, 5, 0, 0]} />
                    <Bar dataKey="data_trust" name="Data Trust" fill="#00D5FF" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="pq-card p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Maintenance Action Status</h3>
              <div className="h-[225px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.maintenance_status}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(45,64,92,0.45)" />
                    <XAxis dataKey="status" tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <YAxis allowDecimals={false} tick={{ fill: '#8EA3BF', fontSize: 10 }} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="count" name="Tasks" fill="#FFB547" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Critical Attention Panel + Recent Activity */}
          <div className="mt-6 grid gap-4 lg:grid-cols-12">
            <div className="pq-card p-5 lg:col-span-8">
              <div className="mb-4 flex items-center justify-between">
                <h3 className="text-base font-bold text-white">Critical Attention Queue</h3>
                <Link to="/app/equipment" className="text-xs font-medium text-[#00D5FF] hover:underline">View all equipment →</Link>
              </div>
              {data.critical_attention_panel.length === 0 ? (
                <p className="py-6 text-center text-sm text-[#9AAAC0]">No equipment currently flagged for attention.</p>
              ) : (
                <div className="space-y-3">
                  {data.critical_attention_panel.map((item: any) => (
                    <Link
                      key={item.equipment_id}
                      to={`/app/equipment/${item.equipment_id}`}
                      className="group block rounded-xl border border-[#2A3B54]/80 bg-[#0A1222]/85 p-4 transition hover:border-[#00D5FF]/55 hover:bg-[#101C31] hover:shadow-glow"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <span className="rounded bg-[#00D5FF]/10 px-2 py-0.5 font-mono text-xs font-bold text-[#00D5FF]">{item.asset_code}</span>
                          <span className="text-sm font-semibold text-white">{item.name}</span>
                          <StatusBadge status={item.status} />
                        </div>
                        <span className="flex items-center gap-1 text-xs font-medium text-[#00D5FF] transition group-hover:translate-x-0.5">
                          Investigate <ArrowRight className="h-3.5 w-3.5" />
                        </span>
                      </div>
                      <div className="mt-2.5 grid gap-2 text-xs text-[#9AAAC0] sm:grid-cols-3">
                        <div><span className="text-[#6B7F99]">Location:</span> {item.location}</div>
                        <div><span className="text-[#6B7F99]">Suspected:</span> <span className="font-medium text-white">{item.detected_issue}</span></div>
                        <div><span className="text-[#6B7F99]">Evidence:</span> {item.evidence}</div>
                      </div>
                      <div className="mt-2 text-[11px] text-[#00E8BD]">
                        {item.recommended_next_action} {item.uncertainty !== null && <span className="font-mono text-[#9AAAC0]">(Uncertainty {item.uncertainty})</span>}
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>

            <div className="pq-card p-5 lg:col-span-4">
              <h3 className="mb-4 text-base font-bold text-white">Recent Audit Activity</h3>
              <div className="space-y-3.5 max-h-[380px] overflow-y-auto pr-1">
                {data.recent_activity.map((ev: any) => (
                  <div key={ev.id} className="relative border-l border-[#27354A] pl-4 pb-1">
                    <span className="absolute -left-[4.5px] top-1.5 h-2 w-2 rounded-full bg-[#00D5FF] shadow-[0_0_8px_#00D5FF]" />
                    <div className="text-xs font-semibold text-white">{titleCase(ev.action.replace('.', ' '))}</div>
                    <div className="text-[11px] text-[#9AAAC0]">{ev.entity_type} • {ev.actor}</div>
                    <div className="mt-0.5 text-[10px] font-mono text-[#6B7F99]">{formatDateTime(ev.timestamp)}</div>
                  </div>
                ))}
                {data.recent_activity.length === 0 && (
                  <p className="text-xs text-[#9AAAC0]">No recorded events yet.</p>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
