import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, FileBarChart2, FilePlus2, History } from 'lucide-react';
import { EmptyState, LoadingSkeleton, PageHeader, StatusBadge } from '../../components/common/UI';
import { apiDownload, apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';
import { formatDateTime, titleCase } from '../../utils/cn';

const REPORT_TYPES = [
  'equipment_health', 'sensor_validation', 'fault_investigation',
  'predictive_analysis', 'simulation_comparison', 'preventive_recommendation',
  'maintenance_completion', 'model_evaluation', 'complete_history',
];

export function ReportsAuditPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);
  const [tab, setTab] = useState<'reports' | 'audit'>('reports');
  const [reportType, setReportType] = useState('fault_investigation');
  const [exportFormat, setExportFormat] = useState<'pdf' | 'csv' | 'xlsx' | 'json'>('pdf');
  const [equipmentId, setEquipmentId] = useState('');

  const { data: assetsData } = useQuery({ queryKey: ['assets-compact'], queryFn: () => apiRequest<{ items: Equipment[] }>('/assets?page_size=100') });
  const { data: repsData, isLoading: repsLoading } = useQuery({ queryKey: ['reports'], queryFn: () => apiRequest<{ items: any[] }>('/reports') });
  const { data: auditData, isLoading: auditLoading } = useQuery({ queryKey: ['audit-logs'], queryFn: () => apiRequest<{ items: any[] }>('/audit'), enabled: tab === 'audit' });

  const genMut = useMutation({
    mutationFn: () =>
      apiRequest<any>('/reports/generate', {
        method: 'POST',
        body: JSON.stringify({
          report_type: reportType,
          export_format: exportFormat,
          equipment_id: equipmentId || undefined,
        }),
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['reports'] });
      qc.invalidateQueries({ queryKey: ['audit-logs'] });
      pushToast({ type: 'success', title: `Report ${res.report_code} generated`, message: `Ready to download as ${res.export_format.toUpperCase()}.` });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Report failed', message: e.message }),
  });

  const reports = repsData?.items || [];
  const audits = auditData?.items || [];

  return (
    <div className="animate-fade-in">
      <PageHeader
        title="Reports & Audit"
        subtitle="Export real PDF, CSV, XLSX, and JSON analysis reports and inspect the append-only system audit trail."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Reports & Audit' }]}
      />

      <div className="mb-5 flex gap-2">
        <button onClick={() => setTab('reports')} className={`rounded-lg border px-4 py-2 text-xs font-medium ${tab === 'reports' ? 'border-[#00D5FF] bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] bg-[#151F31] text-[#9AAAC0]'}`}>
          <FileBarChart2 className="mr-1.5 inline h-3.5 w-3.5" /> Report Center
        </button>
        <button onClick={() => setTab('audit')} className={`rounded-lg border px-4 py-2 text-xs font-medium ${tab === 'audit' ? 'border-[#00D5FF] bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] bg-[#151F31] text-[#9AAAC0]'}`}>
          <History className="mr-1.5 inline h-3.5 w-3.5" /> Immutable Audit Trail
        </button>
      </div>

      {tab === 'reports' ? (
        <div className="space-y-5">
          <div className="pq-card grid gap-3 p-5 sm:grid-cols-12 sm:items-end">
            <div className="sm:col-span-4">
              <label className="mb-1 block text-xs text-[#9AAAC0]">Report Type</label>
              <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="pq-input text-xs">
                {REPORT_TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}
              </select>
            </div>
            <div className="sm:col-span-3">
              <label className="mb-1 block text-xs text-[#9AAAC0]">Equipment Scope</label>
              <select value={equipmentId} onChange={(e) => setEquipmentId(e.target.value)} className="pq-input text-xs">
                <option value="">Fleet / Latest Run</option>
                {(assetsData?.items || []).map((a) => <option key={a.id} value={a.id}>{a.asset_code} — {a.name}</option>)}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs text-[#9AAAC0]">Export Format</label>
              <select value={exportFormat} onChange={(e) => setExportFormat(e.target.value as any)} className="pq-input text-xs uppercase">
                <option value="pdf">PDF (ReportLab)</option>
                <option value="csv">CSV</option>
                <option value="xlsx">XLSX (Excel)</option>
                <option value="json">JSON</option>
              </select>
            </div>
            <div className="sm:col-span-3">
              <button onClick={() => genMut.mutate()} disabled={genMut.isPending} className="pq-btn-primary w-full text-xs">
                <FilePlus2 className="h-3.5 w-3.5" /> {genMut.isPending ? 'Generating...' : 'Generate Report'}
              </button>
            </div>
          </div>

          {repsLoading ? <LoadingSkeleton rows={3} /> : reports.length === 0 ? (
            <EmptyState icon={FileBarChart2} title="No reports generated yet" description="Select a report type and export format above to produce an audit-ready artifact." />
          ) : (
            <div className="pq-card overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-xs">
                <thead className="border-b border-[#27354A] bg-[#0E1626] text-[11px] uppercase text-[#9AAAC0]">
                  <tr><th className="px-4 py-3">Report ID</th><th className="px-4 py-3">Title</th><th className="px-4 py-3">Type</th><th className="px-4 py-3">Format</th><th className="px-4 py-3">Model Ver.</th><th className="px-4 py-3">Created</th><th className="px-4 py-3 text-right">Download</th></tr>
                </thead>
                <tbody className="divide-y divide-[#27354A]/60">
                  {reports.map((r) => (
                    <tr key={r.id}>
                      <td className="px-4 py-3 font-mono text-[#00D5FF]">{r.report_code}</td>
                      <td className="px-4 py-3 text-white">{r.title}</td>
                      <td className="px-4 py-3 text-[#9AAAC0]">{titleCase(r.report_type)}</td>
                      <td className="px-4 py-3 font-mono uppercase text-[#00E0B8]">{r.export_format}</td>
                      <td className="px-4 py-3 font-mono text-[#9AAAC0]">{r.model_version || '—'}</td>
                      <td className="px-4 py-3 font-mono text-[11px] text-[#9AAAC0]">{formatDateTime(r.created_at)}</td>
                      <td className="px-4 py-3 text-right">
                        <button onClick={() => apiDownload(`/reports/${r.id}/download`, `${r.report_code}.${r.export_format}`)} className="pq-btn-secondary py-1 px-2.5 text-[11px]">
                          <Download className="h-3 w-3" /> Download
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : (
        auditLoading ? <LoadingSkeleton rows={5} /> : (
          <div className="pq-card overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead className="border-b border-[#27354A] bg-[#0E1626] text-[11px] uppercase text-[#9AAAC0]">
                <tr><th className="px-4 py-3">Timestamp</th><th className="px-4 py-3">Actor</th><th className="px-4 py-3">Role</th><th className="px-4 py-3">Action</th><th className="px-4 py-3">Entity</th><th className="px-4 py-3">Request ID</th></tr>
              </thead>
              <tbody className="divide-y divide-[#27354A]/60">
                {audits.map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-[#9AAAC0]">{formatDateTime(a.created_at)}</td>
                    <td className="px-4 py-2.5 text-white">{a.actor_email}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={a.actor_role} /></td>
                    <td className="px-4 py-2.5 font-mono text-[#00D5FF]">{a.action}</td>
                    <td className="px-4 py-2.5 text-[#9AAAC0]">{a.entity_type}</td>
                    <td className="px-4 py-2.5 font-mono text-[10px] text-[#6B7F99]">{a.request_id?.slice(0, 12) || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
    </div>
  );
}
