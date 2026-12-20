import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Cloud, Cpu, Database, Mail, RefreshCw, Sparkles, Users } from 'lucide-react';
import { LoadingSkeleton, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import { titleCase } from '../../utils/cn';

export function SettingsPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);
  const [testEmail, setTestEmail] = useState('');

  const { data, isLoading } = useQuery({ queryKey: ['settings-overview'], queryFn: () => apiRequest<any>('/settings/overview') });
  const { data: intData } = useQuery({ queryKey: ['integrations-status'], queryFn: () => apiRequest<any>('/integrations/status') });

  const loadDemoMut = useMutation({
    mutationFn: () => apiRequest<any>('/settings/demo/load', { method: 'POST' }),
    onSuccess: (res) => { qc.invalidateQueries(); pushToast({ type: 'success', title: 'Demonstration Workspace', message: `Status: ${titleCase(res.status)}` }); },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Load failed', message: e.message }),
  });

  const resetDemoMut = useMutation({
    mutationFn: () => apiRequest<any>('/settings/demo/reset', { method: 'POST' }),
    onSuccess: () => { qc.invalidateQueries(); pushToast({ type: 'info', title: 'Demo Workspace Reset', message: 'Synthetic demo assets & analyses cleanly regenerated.' }); },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Reset failed', message: e.message }),
  });

  const emailMut = useMutation({
    mutationFn: () => apiRequest<any>('/integrations/resend/test', { method: 'POST', body: JSON.stringify({ to_email: testEmail }) }),
    onSuccess: (res) => pushToast({ type: res.sent ? 'success' : 'warning', title: res.sent ? 'Resend email dispatched' : 'Resend sandbox/domain notice', message: res.reason || `ID: ${res.id}` }),
    onError: (e: Error) => pushToast({ type: 'error', title: 'Email test failed', message: e.message }),
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  const integ = intData?.integrations || {};

  return (
    <div className="animate-fade-in space-y-5">
      <PageHeader
        title="Settings, Integrations & Research Datasets"
        subtitle="Live masked health across Supabase, Groq, Resend, Sentry, ThingsBoard Cloud, Grafana/Prometheus, Valkey, downloaded datasets, and Hugging Face adapters."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Settings' }]}
      />

      {/* Demo Workspace Controls */}
      <div className="pq-card border-[#FFB547]/35 p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-semibold text-white">Demonstration Workspace Controls</h3>
          <p className="mt-1 text-xs text-[#9AAAC0]">Seed or reset the 5 clearly labeled synthetic HVAC assets (<code className="font-mono">AHU-001</code> to <code className="font-mono">VALVE-001</code>).</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => loadDemoMut.mutate()} disabled={loadDemoMut.isPending} className="pq-btn-primary text-xs"><Sparkles className="h-3.5 w-3.5" /> Load Demo</button>
          <button onClick={() => resetDemoMut.mutate()} disabled={resetDemoMut.isPending} className="pq-btn-secondary text-xs"><RefreshCw className="h-3.5 w-3.5" /> Reset Demo</button>
        </div>
      </div>

      {/* Live External Integrations Grid (Zero secrets ever shown!) */}
      <div className="pq-card p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-white"><Cloud className="h-4 w-4 text-[#00D5FF]" /> Configured Backend Integrations (Secrets Masked)</h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ['Supabase', integ.supabase?.status, integ.supabase?.publishable_key_present ? 'Publishable key loaded • awaiting URL/DB URI' : 'Not set'],
            ['Groq LLM', integ.groq?.status, `Model: ${integ.groq?.model || '—'}`],
            ['Sentry (FastAPI + Py)', integ.sentry?.status, integ.sentry?.fastapi_dsn_present ? 'DSNs loaded & active' : 'Not set'],
            ['ThingsBoard Cloud', integ.thingsboard?.status, integ.thingsboard?.server_url || '—'],
            ['Resend Email', integ.resend?.status, `From: ${integ.resend?.from_email || '—'}`],
            ['Grafana / Prometheus', integ.grafana?.status, `Metrics: ${integ.grafana?.prometheus_metrics_endpoint || '/metrics'}`],
            ['Valkey / Cache', integ.valkey?.status, 'In-memory TTL fallback active'],
            ['Database', data?.integrations?.database, '45 normalized ORM tables'],
          ].map(([name, status, sub]) => (
            <div key={String(name)} className="rounded-lg border border-[#27354A] bg-[#0A1222] p-3 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-white">{name}</span>
                <StatusBadge status={String(status || '').includes('active') || String(status || '').includes('configured') || String(status || '').includes('ready') ? 'active' : 'warning'} />
              </div>
              <div className="mt-1.5 text-[10.5px] text-[#9AAAC0] truncate" title={String(sub)}>{sub}</div>
            </div>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-2 items-center">
          <input value={testEmail} onChange={(e) => setTestEmail(e.target.value)} type="email" placeholder="Send test alert via Resend..." className="pq-input max-w-xs py-1.5 text-xs" />
          <button onClick={() => emailMut.mutate()} disabled={!testEmail.includes('@') || emailMut.isPending} className="pq-btn-secondary py-1.5 text-xs"><Mail className="h-3.5 w-3.5" /> Test Resend</button>
        </div>
      </div>

      {/* Downloaded Research Datasets */}
      <div className="pq-card p-5 overflow-x-auto">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-white"><Database className="h-4 w-4 text-[#00E8BD]" /> Downloaded Real Research Datasets (Provenance Manifest)</h3>
        <table className="w-full min-w-[700px] text-left text-xs">
          <thead className="border-b border-[#27354A] text-[10px] uppercase text-[#9AAAC0]"><tr><th className="py-2 pr-3">Dataset</th><th className="py-2 pr-3">Status</th><th className="py-2 pr-3">License</th><th className="py-2 pr-3">Files / Size</th><th className="py-2">Usage / Caveat</th></tr></thead>
          <tbody className="divide-y divide-[#27354A]/50">
            {(intData?.downloaded_datasets || []).map((d: any, i: number) => (
              <tr key={i}>
                <td className="py-2.5 pr-3 font-mono text-[#00D5FF]">{d.repo_id || d.source || d.query}</td>
                <td className="py-2.5 pr-3"><StatusBadge status={String(d.status || '').includes('download') || d.status === 'portal_verified' ? 'passed' : 'warning'} /></td>
                <td className="py-2.5 pr-3 text-[#9AAAC0]">{d.license || 'Verify'}</td>
                <td className="py-2.5 pr-3 font-mono text-white">{d.file_count ?? (d.downloaded_files || []).length}{d.total_mb ? ` (${d.total_mb} MB)` : ''}</td>
                <td className="py-2.5 text-[11px] text-[#C7D3E3]">{d.caveat || d.purpose}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Hugging Face Foundation Model Adapters */}
      <div className="pq-card p-5 overflow-x-auto">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-white"><Cpu className="h-4 w-4 text-[#00D5FF]" /> Hugging Face Foundation Model Adapters</h3>
        <table className="w-full min-w-[820px] text-left text-xs">
          <thead className="border-b border-[#27354A] text-[10px] uppercase text-[#9AAAC0]"><tr><th className="py-2 pr-3">Model Repo</th><th className="py-2 pr-3">Local Size</th><th className="py-2 pr-3">Params</th><th className="py-2 pr-3">Runtime / Forward Pass</th><th className="py-2">Verification Status</th></tr></thead>
          <tbody className="divide-y divide-[#27354A]/50">
            {(intData?.hf_foundation_models || []).map((m: any) => (
              <tr key={m.model_id}>
                <td className="py-2.5 pr-3 font-mono text-[#00E8BD]">{m.model_id}</td>
                <td className="py-2.5 pr-3 font-mono text-white">{m.downloaded_mb !== undefined ? `${m.downloaded_mb} MB` : '—'}</td>
                <td className="py-2.5 pr-3 font-mono text-[#00D5FF]">{m.max_parameters ? `${(m.max_parameters / 1e6).toFixed(1)}M` : '—'}</td>
                <td className="py-2.5 pr-3 text-[11px] text-[#C7D3E3]">{m.runtime || 'PyTorch CPU'}{m.forward_pass_latency_ms ? ` • ${m.forward_pass_latency_ms} ms` : ''}</td>
                <td className="py-2.5 text-[11px]">
                  <StatusBadge status={m.forward_pass_executed ? 'passed' : String(m.status || '').includes('defect') ? 'critical' : 'warning'} />{' '}
                  <span className="ml-1 text-[#9AAAC0]">{m.forward_pass_executed ? 'Live CPU OK' : titleCase(m.status)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="mt-3"><TrustNote text="Time-RCD (zero-shot anomaly) and IBM Granite TTM-R2 (zero-shot forecasting) execute live CPU PyTorch forward passes inside Fault Intelligence & Forecasting Lab. anomalyBert's upstream HF repo omits model.onnx.data. Kumo-Anomaly, MOMENT-1-large, and TiRex-2 have verified checkpoints on disk." /></div>
      </div>

      {/* Team Members */}
      <div className="pq-card p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-white"><Users className="h-4 w-4 text-[#00D5FF]" /> Organization Members</h3>
        <div className="grid gap-2 sm:grid-cols-2 text-xs">
          {(data?.team || []).map((m: any) => (
            <div key={m.id} className="flex items-center justify-between rounded-lg border border-[#27354A] bg-[#0A1222] px-3 py-2.5">
              <div><div className="font-medium text-white">{m.full_name}</div><div className="text-[11px] text-[#9AAAC0]">{m.email}</div></div>
              <StatusBadge status={m.role} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
