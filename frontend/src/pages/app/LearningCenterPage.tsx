import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, GraduationCap, Play, ShieldCheck, X } from 'lucide-react';
import { EmptyState, LoadingSkeleton, PageHeader, StatusBadge, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import { titleCase } from '../../utils/cn';

export function LearningCenterPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);
  const [family, setFamily] = useState('random_forest');

  const { data: fbData, isLoading: fl } = useQuery({ queryKey: ['learning-feedback'], queryFn: () => apiRequest<{ items: any[] }>('/learning/feedback') });
  const { data: dsData } = useQuery({ queryKey: ['learning-datasets'], queryFn: () => apiRequest<{ items: any[] }>('/learning/datasets') });
  const { data: modelsData } = useQuery({ queryKey: ['models'], queryFn: () => apiRequest<{ items: any[] }>('/models') });

  const verifyMut = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      apiRequest(`/learning/feedback/${id}/verify?approve=${approve}`, { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['learning-feedback'] });
      qc.invalidateQueries({ queryKey: ['trust-overview'] });
      pushToast({ type: 'success', title: 'Feedback verification updated' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Verification failed', message: e.message }),
  });

  const trainMut = useMutation({
    mutationFn: () => apiRequest<any>(`/learning/train-candidate?model_family=${family}`, { method: 'POST' }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['learning-datasets'] });
      qc.invalidateQueries({ queryKey: ['models'] });
      pushToast({ type: 'success', title: 'Candidate model trained offline', message: `Versioned dataset ${res.dataset_version} awaiting human approval.` });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Training failed', message: e.message }),
  });

  const promoteMut = useMutation({
    mutationFn: (modelId: string) =>
      apiRequest(`/models/${modelId}/promote`, { method: 'POST', body: JSON.stringify({ reason: 'Authorized reviewer verified holdout metrics and governance checklist.' }) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['models'] });
      pushToast({ type: 'success', title: 'Model promoted', message: 'Previous active version preserved for rollback.' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Promotion denied', message: e.message }),
  });

  const feedback = fbData?.items || [];
  const candidates = (modelsData?.items || []).filter((m) => m.approval_status === 'candidate');

  return (
    <div className="animate-fade-in">
      <PageHeader
        title="AI Learning Center"
        subtitle="Controlled continuous learning loop: verify technician feedback → version dataset → train candidate offline → human promotion gate."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'AI Learning Center' }]}
        actions={
          <div className="flex items-center gap-2">
            <select value={family} onChange={(e) => setFamily(e.target.value)} className="pq-input w-40 py-1.5 text-xs">
              <option value="random_forest">Random Forest</option>
              <option value="xgboost">XGBoost</option>
            </select>
            <button onClick={() => trainMut.mutate()} disabled={trainMut.isPending} className="pq-btn-primary text-xs">
              <Play className="h-3.5 w-3.5" /> {trainMut.isPending ? 'Training...' : 'Train Candidate Offline'}
            </button>
          </div>
        }
      />

      <div className="pq-card mb-5 p-4 text-xs">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-6 text-center">
          {['1. AI Hypothesis', '2. Field Inspection', '3. Technician Log', '4. Supervisor Verify', '5. Offline Train', '6. Human Promote'].map((s) => (
            <div key={s} className="rounded-lg border border-[#27354A] bg-[#0F1826] px-2 py-2 font-medium text-[#00D5FF]">{s}</div>
          ))}
        </div>
      </div>

      {/* Candidate Approval Queue */}
      {candidates.length > 0 && (
        <div className="pq-card mb-5 border-[#7C5CFF]/40 p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <ShieldCheck className="h-4 w-4 text-[#B6A4FF]" /> Candidate Models Awaiting Human Promotion
          </h3>
          <div className="space-y-2.5">
            {candidates.map((m) => (
              <div key={m.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#27354A] bg-[#0F1826] p-3 text-xs">
                <div>
                  <div className="font-semibold text-white">{m.model_name} <span className="font-mono text-[#00D5FF]">({m.version})</span></div>
                  <div className="text-[11px] text-[#9AAAC0]">Dataset: {m.dataset_version} • F1: {m.latest_evaluation?.f1_score ?? '—'} • FAR: {m.latest_evaluation?.false_alarm_rate ?? '—'}</div>
                </div>
                <button onClick={() => promoteMut.mutate(m.id)} className="pq-btn-primary py-1.5 px-3 text-xs">Approve &amp; Promote</button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Feedback Queue */}
      <div className="pq-card overflow-x-auto p-5 mb-5">
        <h3 className="mb-3 text-sm font-semibold text-white">Technician Outcome Feedback Queue</h3>
        {fl ? <LoadingSkeleton rows={3} /> : feedback.length === 0 ? (
          <EmptyState icon={GraduationCap} title="No feedback submitted yet" description="Complete a work order in Maintenance Operations to record real outcomes for learning review." />
        ) : (
          <table className="w-full min-w-[740px] text-left text-xs">
            <thead className="border-b border-[#27354A] text-[11px] uppercase text-[#9AAAC0]">
              <tr><th className="py-2 pr-3">Asset</th><th className="py-2 pr-3">Predicted</th><th className="py-2 pr-3">Actual Found</th><th className="py-2 pr-3">Evidence</th><th className="py-2 pr-3">Status</th><th className="py-2 text-right">Gate</th></tr>
            </thead>
            <tbody className="divide-y divide-[#27354A]/60">
              {feedback.map((f) => (
                <tr key={f.id}>
                  <td className="py-2.5 pr-3 font-mono text-[#00D5FF]">{f.asset_code}</td>
                  <td className="py-2.5 pr-3 text-[#9AAAC0]">{titleCase(f.predicted_label)}</td>
                  <td className="py-2.5 pr-3 font-medium text-white">{titleCase(f.actual_label)}</td>
                  <td className="py-2.5 pr-3 text-[#C7D3E3] max-w-[240px] truncate">{f.evidence_summary}</td>
                  <td className="py-2.5 pr-3"><StatusBadge status={f.verification_status} /></td>
                  <td className="py-2.5 text-right">
                    {f.verification_status === 'unverified' && (
                      <div className="inline-flex gap-1.5">
                        <button onClick={() => verifyMut.mutate({ id: f.id, approve: true })} className="rounded border border-[#23C98A]/40 bg-[#23C98A]/10 px-2 py-1 text-[11px] text-[#23C98A]"><CheckCircle2 className="inline h-3 w-3" /> Verify</button>
                        <button onClick={() => verifyMut.mutate({ id: f.id, approve: false })} className="rounded border border-[#FF5268]/40 bg-[#FF5268]/10 px-2 py-1 text-[11px] text-[#FF8596]"><X className="inline h-3 w-3" /></button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Dataset Versions */}
      <div className="pq-card p-5">
        <h3 className="mb-2 text-sm font-semibold text-white">Versioned Learning Datasets ({(dsData?.items || []).length})</h3>
        <div className="space-y-2 text-xs">
          {(dsData?.items || []).map((d) => (
            <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#27354A] bg-[#0F1826] px-3 py-2">
              <span className="font-mono text-[#00E0B8]">{d.dataset_version}</span>
              <span className="text-[#9AAAC0]">{d.record_count} verified record(s) {d.is_demo_only && '• synthetic baseline augmented'}</span>
              <StatusBadge status={d.status} />
            </div>
          ))}
        </div>
        <div className="mt-3"><TrustNote text="Unverified technician comments are never treated as ground truth automatically." /></div>
      </div>
    </div>
  );
}
