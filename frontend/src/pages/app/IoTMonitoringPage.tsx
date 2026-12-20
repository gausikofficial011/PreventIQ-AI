import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CloudUpload, Cpu, Plus, Radio } from 'lucide-react';
import { EmptyState, LoadingSkeleton, Modal, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';
import { formatDateTime } from '../../utils/cn';

export function IoTMonitoringPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const [regOpen, setRegOpen] = useState(false);
  const [devForm, setDevForm] = useState({ equipment_id: '', device_key: '', device_name: '', protocol: 'thingsboard_http' });
  const [tbSample, setTbSample] = useState({ supply_air_temperature: 14.2, pressure_differential: 152.0, airflow: 9850.0, fan_power: 11.4 });

  const { data, isLoading } = useQuery({ queryKey: ['iot-devices'], queryFn: () => apiRequest<any>('/iot/devices') });
  const { data: assetsData } = useQuery({ queryKey: ['assets-compact'], queryFn: () => apiRequest<{ items: Equipment[] }>('/assets?page_size=100') });

  const regMut = useMutation({
    mutationFn: (body: any) => apiRequest('/iot/devices/register', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['iot-devices'] });
      setRegOpen(false);
      pushToast({ type: 'success', title: 'IoT Device registered' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Registration failed', message: e.message }),
  });

  const pushMut = useMutation({
    mutationFn: () => apiRequest<any>('/iot/thingsboard/push', { method: 'POST', body: JSON.stringify(tbSample) }),
    onSuccess: (res) => {
      pushToast({
        type: res.pushed ? 'success' : 'warning',
        title: res.pushed ? 'Telemetry pushed to ThingsBoard Cloud' : 'ThingsBoard push failed',
        message: res.pushed ? `HTTP ${res.http_status} accepted via backend-protected token.` : res.reason,
      });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Push failed', message: e.message }),
  });

  const devices = data?.items || [];
  const tb = data?.thingsboard_status;
  const assets = assetsData?.items || [];

  return (
    <div className="animate-fade-in space-y-5">
      <PageHeader
        title="IoT Monitoring (ThingsBoard Cloud)"
        subtitle="Connect physical or simulated HVAC devices via backend-protected tokens, ingest HTTP/MQTT webhooks, and monitor live telemetry health."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'IoT Monitoring' }]}
        actions={
          <button onClick={() => { setDevForm({ ...devForm, equipment_id: assets[0]?.id || '' }); setRegOpen(true); }} className="pq-btn-primary text-xs">
            <Plus className="h-3.5 w-3.5" /> Register IoT Device
          </button>
        }
      />

      {/* ThingsBoard Live Connector Card */}
      <div className="pq-card border-[#00D5FF]/35 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#00D5FF]/35 bg-[#00D5FF]/10 text-[#00D5FF]">
              <Radio className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-white">ThingsBoard Cloud HTTP Bridge</div>
              <div className="font-mono text-[11px] text-[#9AAAC0]">{tb?.server_url || 'https://thingsboard.cloud'} • Device token kept backend-only</div>
            </div>
          </div>
          <StatusBadge status={tb?.configured ? 'active' : 'unverified'} />
        </div>

        <div className="grid gap-3 sm:grid-cols-5 sm:items-end">
          <div><label className="mb-1 block text-[11px] text-[#9AAAC0]">SAT (°C)</label><input type="number" step="0.1" value={tbSample.supply_air_temperature} onChange={(e) => setTbSample({ ...tbSample, supply_air_temperature: Number(e.target.value) })} className="pq-input text-xs font-mono" /></div>
          <div><label className="mb-1 block text-[11px] text-[#9AAAC0]">Filter ΔP (Pa)</label><input type="number" value={tbSample.pressure_differential} onChange={(e) => setTbSample({ ...tbSample, pressure_differential: Number(e.target.value) })} className="pq-input text-xs font-mono" /></div>
          <div><label className="mb-1 block text-[11px] text-[#9AAAC0]">Airflow (CFM)</label><input type="number" value={tbSample.airflow} onChange={(e) => setTbSample({ ...tbSample, airflow: Number(e.target.value) })} className="pq-input text-xs font-mono" /></div>
          <div><label className="mb-1 block text-[11px] text-[#9AAAC0]">Fan kW</label><input type="number" step="0.1" value={tbSample.fan_power} onChange={(e) => setTbSample({ ...tbSample, fan_power: Number(e.target.value) })} className="pq-input text-xs font-mono" /></div>
          <button onClick={() => pushMut.mutate()} disabled={pushMut.isPending} className="pq-btn-primary text-xs">
            <CloudUpload className="h-3.5 w-3.5" /> {pushMut.isPending ? 'Sending...' : 'Push Telemetry'}
          </button>
        </div>
      </div>

      {/* Devices List */}
      {isLoading ? <LoadingSkeleton rows={3} /> : devices.length === 0 ? (
        <EmptyState icon={Cpu} title="No IoT device mappings registered" description="Link a ThingsBoard device key or webhook source to any registered AHU to stream live telemetry into the Digital Twin." />
      ) : (
        <div className="pq-card overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="border-b border-[#27354A] bg-[#0E1626] text-[11px] uppercase text-[#9AAAC0]">
              <tr><th className="px-4 py-3">Device Key</th><th className="px-4 py-3">Name</th><th className="px-4 py-3">Asset</th><th className="px-4 py-3">Protocol</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Last Telemetry</th></tr>
            </thead>
            <tbody className="divide-y divide-[#27354A]/60">
              {devices.map((d: any) => (
                <tr key={d.id}>
                  <td className="px-4 py-3 font-mono text-[#00D5FF]">{d.device_key}</td>
                  <td className="px-4 py-3 font-medium text-white">{d.device_name}</td>
                  <td className="px-4 py-3 font-mono text-[#00E8BD]">{d.asset_code}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-[#9AAAC0]">{d.protocol}</td>
                  <td className="px-4 py-3"><StatusBadge status={d.connection_status} /></td>
                  <td className="px-4 py-3 font-mono text-[11px] text-[#9AAAC0]">{formatDateTime(d.last_telemetry_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <TrustNote text="ThingsBoard access tokens are stored exclusively in backend .env and never exposed in browser network payloads or React bundles. Webhook ingestion endpoint: POST /api/v1/iot/telemetry/webhook." />

      <Modal open={regOpen} title="Register IoT Device Mapping" onClose={() => setRegOpen(false)}>
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); regMut.mutate(devForm); }}>
          <div><label className="mb-1 block text-xs text-[#9AAAC0]">Equipment Asset</label><select value={devForm.equipment_id} onChange={(e) => setDevForm({ ...devForm, equipment_id: e.target.value })} className="pq-input text-xs">{assets.map((a) => <option key={a.id} value={a.id}>{a.asset_code} — {a.name}</option>)}</select></div>
          <div><label className="mb-1 block text-xs text-[#9AAAC0]">Device Key *</label><input required value={devForm.device_key} onChange={(e) => setDevForm({ ...devForm, device_key: e.target.value })} className="pq-input text-xs font-mono" placeholder="TB-AHU-001" /></div>
          <div><label className="mb-1 block text-xs text-[#9AAAC0]">Display Name *</label><input required value={devForm.device_name} onChange={(e) => setDevForm({ ...devForm, device_name: e.target.value })} className="pq-input text-xs" placeholder="Main Building AHU Gateway" /></div>
          <div><label className="mb-1 block text-xs text-[#9AAAC0]">Protocol</label><select value={devForm.protocol} onChange={(e) => setDevForm({ ...devForm, protocol: e.target.value })} className="pq-input text-xs"><option value="thingsboard_http">ThingsBoard HTTP</option><option value="mqtt_bridge">MQTT Bridge</option><option value="generic_webhook">Generic Webhook</option></select></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRegOpen(false)} className="pq-btn-secondary text-xs">Cancel</button>
            <button type="submit" disabled={regMut.isPending} className="pq-btn-primary text-xs">Register Device</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
