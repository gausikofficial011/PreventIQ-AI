import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Plus, Wrench } from 'lucide-react';
import { DemoBanner, EmptyState, LoadingSkeleton, Modal, PageHeader, StatusBadge } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';
import { formatDateTime } from '../../utils/cn';

export function MaintenanceOpsPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const [createOpen, setCreateOpen] = useState(false);
  const [completeTarget, setCompleteTarget] = useState<any>(null);
  const [newTask, setNewTask] = useState({ equipment_id: '', title: '', description: '', priority: 'medium', estimated_duration_hours: 2 });
  const [outcomeForm, setOutcomeForm] = useState({
    actual_fault_found: 'filter_restriction',
    inspection_result: '',
    repair_performed: '',
    parts_replaced: '',
    actual_duration_hours: 2,
    actual_cost_usd: 250,
    technician_notes: '',
  });

  const { data, isLoading } = useQuery({ queryKey: ['actions-all'], queryFn: () => apiRequest<any>('/actions') });
  const { data: assetsData } = useQuery({ queryKey: ['assets-compact'], queryFn: () => apiRequest<{ items: Equipment[] }>('/assets?page_size=100') });

  const createMut = useMutation({
    mutationFn: (body: any) => apiRequest('/actions', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['actions-all'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      setCreateOpen(false);
      pushToast({ type: 'success', title: 'Work order created' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Creation failed', message: e.message }),
  });

  const statusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiRequest(`/actions/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['actions-all'] });
      pushToast({ type: 'success', title: 'Task status updated' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Update failed', message: e.message }),
  });

  const completeMut = useMutation({
    mutationFn: ({ id, body }: { id: string; body: any }) =>
      apiRequest(`/actions/${id}/complete`, { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['actions-all'] });
      qc.invalidateQueries({ queryKey: ['learning-feedback'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      setCompleteTarget(null);
      pushToast({ type: 'success', title: 'Maintenance outcome recorded', message: 'Feedback queued for supervisor verification in AI Learning Center.' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Completion failed', message: e.message }),
  });

  const tasks = data?.tasks || [];
  const assets = assetsData?.items || [];

  return (
    <div className="animate-fade-in">
      {tasks.some((t: any) => t.is_demo) && <DemoBanner />}
      <PageHeader
        title="Maintenance Operations"
        subtitle="Manage work orders across the full lifecycle and capture verified technician outcomes for continuous learning."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Maintenance Operations' }]}
        actions={
          <button
            onClick={() => {
              setNewTask({ ...newTask, equipment_id: assets[0]?.id || '' });
              setCreateOpen(true);
            }}
            className="pq-btn-primary text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> New Work Order
          </button>
        }
      />

      {isLoading ? <LoadingSkeleton rows={4} /> : tasks.length === 0 ? (
        <EmptyState icon={Wrench} title="No maintenance tasks yet" description="Approve recommendations in Action Planner or create a manual work order." />
      ) : (
        <div className="pq-card overflow-x-auto">
          <table className="w-full min-w-[880px] text-left text-xs">
            <thead className="border-b border-[#27354A] bg-[#0E1626] text-[11px] uppercase text-[#9AAAC0]">
              <tr>
                <th className="px-4 py-3">Task ID</th><th className="px-4 py-3">Asset</th><th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Priority</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Due Date</th>
                <th className="px-4 py-3 text-right">Workflow</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#27354A]/60">
              {tasks.map((t: any) => (
                <tr key={t.id} className="hover:bg-[#1B2940]/40">
                  <td className="px-4 py-3 font-mono font-semibold text-[#00D5FF]">{t.task_code}</td>
                  <td className="px-4 py-3 font-mono text-white">{t.asset_code}</td>
                  <td className="px-4 py-3 text-[#C7D3E3] max-w-[280px] truncate">{t.title}</td>
                  <td className="px-4 py-3"><StatusBadge status={t.priority} /></td>
                  <td className="px-4 py-3">
                    <select
                      value={t.status}
                      onChange={(e) => statusMut.mutate({ id: t.id, status: e.target.value })}
                      className="rounded border border-[#27354A] bg-[#0D1524] px-2 py-1 text-[11px] text-white"
                    >
                      {['pending_review', 'approved', 'scheduled', 'in_progress', 'waiting_for_parts', 'completed', 'cancelled', 'rejected'].map((s) => (
                        <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-[#9AAAC0]">{formatDateTime(t.due_date)}</td>
                  <td className="px-4 py-3 text-right">
                    {t.status !== 'completed' && (
                      <button onClick={() => setCompleteTarget(t)} className="pq-btn-primary py-1 px-2.5 text-[11px]">
                        <CheckCircle2 className="h-3 w-3" /> Complete &amp; Log Outcome
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Create Work Order Modal */}
      <Modal open={createOpen} title="Create Maintenance Work Order" onClose={() => setCreateOpen(false)}>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            createMut.mutate({ ...newTask, estimated_duration_hours: Number(newTask.estimated_duration_hours) });
          }}
        >
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Equipment</label>
            <select value={newTask.equipment_id} onChange={(e) => setNewTask({ ...newTask, equipment_id: e.target.value })} className="pq-input text-xs">
              {assets.map((a) => <option key={a.id} value={a.id}>{a.asset_code} — {a.name}</option>)}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Title *</label>
            <input required value={newTask.title} onChange={(e) => setNewTask({ ...newTask, title: e.target.value })} className="pq-input text-xs" placeholder="Inspect cooling valve actuator" />
          </div>
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Description *</label>
            <textarea required rows={3} value={newTask.description} onChange={(e) => setNewTask({ ...newTask, description: e.target.value })} className="pq-input text-xs" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Priority</label>
              <select value={newTask.priority} onChange={(e) => setNewTask({ ...newTask, priority: e.target.value })} className="pq-input text-xs">
                <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Est. Duration (hours)</label>
              <input type="number" min={0.5} step={0.5} value={newTask.estimated_duration_hours} onChange={(e) => setNewTask({ ...newTask, estimated_duration_hours: Number(e.target.value) })} className="pq-input text-xs" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="pq-btn-secondary text-xs">Cancel</button>
            <button type="submit" disabled={createMut.isPending} className="pq-btn-primary text-xs">Create Work Order</button>
          </div>
        </form>
      </Modal>

      {/* Complete Task & Technician Feedback Modal */}
      <Modal open={!!completeTarget} title={`Complete ${completeTarget?.task_code} — Technician Outcome`} onClose={() => setCompleteTarget(null)}>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            completeMut.mutate({
              id: completeTarget.id,
              body: {
                ...outcomeForm,
                parts_replaced: outcomeForm.parts_replaced.split(',').map((s) => s.trim()).filter(Boolean),
                actual_duration_hours: Number(outcomeForm.actual_duration_hours),
                actual_cost_usd: Number(outcomeForm.actual_cost_usd),
                verification_status: 'unverified',
              },
            });
          }}
        >
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Actual Fault Found</label>
            <select value={outcomeForm.actual_fault_found} onChange={(e) => setOutcomeForm({ ...outcomeForm, actual_fault_found: e.target.value })} className="pq-input text-xs">
              <option value="filter_restriction">Air-Filter Restriction</option>
              <option value="cooling_coil_degradation">Cooling-Coil Degradation</option>
              <option value="valve_malfunction">Valve Malfunction</option>
              <option value="sensor_malfunction">Sensor Malfunction / Drift</option>
              <option value="abnormal_airflow">Abnormal Airflow</option>
              <option value="normal">No Fault Found (Normal)</option>
              <option value="other">Other Mechanical Issue</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Inspection Result *</label>
            <textarea required rows={2} value={outcomeForm.inspection_result} onChange={(e) => setOutcomeForm({ ...outcomeForm, inspection_result: e.target.value })} className="pq-input text-xs" placeholder="Measured actual ΔP with calibrated manometer..." />
          </div>
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Repair Performed *</label>
            <textarea required rows={2} value={outcomeForm.repair_performed} onChange={(e) => setOutcomeForm({ ...outcomeForm, repair_performed: e.target.value })} className="pq-input text-xs" placeholder="Replaced filter media bank and reset BMS alert..." />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Parts (comma-sep)</label><input value={outcomeForm.parts_replaced} onChange={(e) => setOutcomeForm({ ...outcomeForm, parts_replaced: e.target.value })} className="pq-input text-xs" placeholder="MERV-13 x4" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Actual Hours</label><input type="number" step={0.5} min={0.5} value={outcomeForm.actual_duration_hours} onChange={(e) => setOutcomeForm({ ...outcomeForm, actual_duration_hours: Number(e.target.value) })} className="pq-input text-xs" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Actual Cost ($)</label><input type="number" min={0} value={outcomeForm.actual_cost_usd} onChange={(e) => setOutcomeForm({ ...outcomeForm, actual_cost_usd: Number(e.target.value) })} className="pq-input text-xs" /></div>
          </div>
          <p className="text-[11px] text-[#FFB547]">Outcome is stored as Unverified until a supervisor validates it in AI Learning Center — preventing unreviewed notes from polluting training sets.</p>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCompleteTarget(null)} className="pq-btn-secondary text-xs">Cancel</button>
            <button type="submit" disabled={completeMut.isPending} className="pq-btn-primary text-xs">Submit Outcome</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
