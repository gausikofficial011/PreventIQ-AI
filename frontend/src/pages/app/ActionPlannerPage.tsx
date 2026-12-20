import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarClock, Check, HelpCircle, Sparkles, X } from 'lucide-react';
import { DemoBanner, EmptyState, LoadingSkeleton, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import { formatDateTime } from '../../utils/cn';

export function ActionPlannerPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);
  const [horizonDays, setHorizonDays] = useState(5);

  const { data, isLoading } = useQuery({
    queryKey: ['actions-all'],
    queryFn: () => apiRequest<any>('/actions'),
  });

  const optimizeMut = useMutation({
    mutationFn: () => apiRequest<any>('/actions/optimize', { method: 'POST', body: JSON.stringify({ horizon_days: horizonDays, hours_per_day: 8 }) }),
    onSuccess: (res) => pushToast({ type: 'success', title: `Schedule optimized (${res.solver})`, message: `Assigned ${res.total_scheduled} recommendation(s) across ${horizonDays} day(s).` }),
    onError: (e: Error) => pushToast({ type: 'error', title: 'Optimization failed', message: e.message }),
  });

  const reviewMut = useMutation({
    mutationFn: ({ id, action, notes }: { id: string; action: 'approve' | 'reject' | 'request-info'; notes?: string }) =>
      apiRequest(`/actions/${id}/${action}`, { method: 'POST', body: JSON.stringify({ notes }) }),
    onSuccess: (_d, vars) => {
      qc.invalidateQueries({ queryKey: ['actions-all'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      pushToast({ type: 'success', title: `Recommendation ${vars.action.replace('-', ' ')}` });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Action denied or failed', message: e.message }),
  });

  const recs = data?.recommendations || [];
  const opt = optimizeMut.data;

  return (
    <div className="animate-fade-in">
      {recs.some((r: any) => r.is_demo) && <DemoBanner />}
      <PageHeader
        title="Action Planner & Smart Maintenance Optimizer"
        subtitle="Human-supervised preventive recommendations optimized with Google OR-Tools CP-SAT. Zero autonomous shutdowns."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Action Planner' }]}
        actions={
          <div className="flex items-center gap-2">
            <select value={horizonDays} onChange={(e) => setHorizonDays(Number(e.target.value))} className="pq-input w-28 py-1.5 text-xs">
              <option value={3}>3 days</option>
              <option value={5}>5 days</option>
              <option value={7}>7 days</option>
            </select>
            <button onClick={() => optimizeMut.mutate()} disabled={optimizeMut.isPending} className="pq-btn-primary text-xs">
              <Sparkles className="h-3.5 w-3.5" /> {optimizeMut.isPending ? 'Solving CP-SAT...' : 'Optimize Schedule'}
            </button>
          </div>
        }
      />

      {opt && (
        <div className="pq-card mb-6 border-[#00D5FF]/35 p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
              <CalendarClock className="h-4 w-4 text-[#00D5FF]" /> OR-Tools Proposed Schedule
            </h3>
            <div className="flex gap-3 font-mono text-[11px] text-[#00E0B8]">
              <span>Solver: {opt.solver}</span>
              <span>Scheduled: {opt.total_scheduled}/{opt.total_items}</span>
              <span>Crew Utilization: {opt.utilization_pct}%</span>
            </div>
          </div>
          {opt.schedule.length === 0 ? (
            <p className="text-xs text-[#9AAAC0]">No eligible pending recommendations to schedule.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b border-[#27354A] text-[10px] uppercase text-[#9AAAC0]">
                  <tr><th className="py-2 pr-3">Day</th><th className="py-2 pr-3">Asset</th><th className="py-2 pr-3">Action</th><th className="py-2 pr-3">Assigned Crew</th><th className="py-2 pr-3">Window</th><th className="py-2">Priority</th></tr>
                </thead>
                <tbody className="divide-y divide-[#27354A]/50">
                  {opt.schedule.map((s: any) => (
                    <tr key={s.id}>
                      <td className="py-2 pr-3 font-mono text-[#00D5FF]">Day {s.day_index}</td>
                      <td className="py-2 pr-3 font-mono text-white">{s.equipment_code}</td>
                      <td className="py-2 pr-3 text-[#C7D3E3]">{s.title}</td>
                      <td className="py-2 pr-3 text-[#00E0B8]">{s.technician_name}</td>
                      <td className="py-2 pr-3 font-mono text-[11px] text-[#9AAAC0]">{formatDateTime(s.suggested_start)} ({s.estimated_duration_hours}h)</td>
                      <td className="py-2"><StatusBadge status={s.priority} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {isLoading ? <LoadingSkeleton rows={4} /> : recs.length === 0 ? (
        <EmptyState icon={CalendarClock} title="No recommendations yet" description="Run Fault Intelligence on equipment with abnormal telemetry to generate evidence-backed recommendations." />
      ) : (
        <div className="space-y-4">
          {recs.map((r: any) => (
            <div key={r.id} className="pq-card p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-[#00D5FF]">{r.asset_code}</span>
                    <StatusBadge status={r.priority} />
                    <StatusBadge status={r.approval_status} />
                  </div>
                  <h3 className="mt-1.5 text-base font-semibold text-white">{r.title}</h3>
                  <p className="mt-1 text-xs text-[#C7D3E3]">{r.recommended_action}</p>
                </div>
                <div className="text-right font-mono text-xs text-[#9AAAC0]">
                  <div>Est. {r.estimated_duration_hours}h • ${r.estimated_cost_usd}</div>
                  <div className="text-[11px] text-[#00E0B8]">{(r.required_skills || []).join(', ') || 'General HVAC'}</div>
                </div>
              </div>

              <div className="mt-3 grid gap-2 rounded-lg border border-[#27354A] bg-[#0F1826] p-3 text-xs sm:grid-cols-2">
                <div><span className="text-[#6B7F99]">Rationale:</span> <span className="text-[#C7D3E3]">{r.rationale}</span></div>
                <div><span className="text-[#6B7F99]">Expected Benefit:</span> <span className="text-[#C7D3E3]">{r.expected_benefit}</span></div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <div className="text-[11px] text-[#9AAAC0]">
                  Evidence: {(r.supporting_evidence || []).join(' • ')}
                </div>
                {r.approval_status === 'pending_review' || r.approval_status === 'info_requested' ? (
                  <div className="flex flex-wrap gap-2">
                    <button onClick={() => reviewMut.mutate({ id: r.id, action: 'approve', notes: 'Approved for inspection dispatch.' })} className="pq-btn-primary py-1.5 px-3 text-xs">
                      <Check className="h-3.5 w-3.5" /> Approve
                    </button>
                    <button onClick={() => reviewMut.mutate({ id: r.id, action: 'request-info', notes: 'Verify manual manometer reading first.' })} className="pq-btn-secondary py-1.5 px-3 text-xs">
                      <HelpCircle className="h-3.5 w-3.5" /> Request Info
                    </button>
                    <button onClick={() => reviewMut.mutate({ id: r.id, action: 'reject', notes: 'Deferred pending operational review.' })} className="pq-btn-danger py-1.5 px-3 text-xs">
                      <X className="h-3.5 w-3.5" /> Reject
                    </button>
                  </div>
                ) : (
                  <span className="text-xs text-[#9AAAC0]">Reviewed • {r.review_notes || r.approval_status}</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="mt-5">
        <TrustNote text="All recommendations require explicit manager/admin approval (enforced server-side by RBAC permission 'actions:approve')." />
      </div>
    </div>
  );
}
