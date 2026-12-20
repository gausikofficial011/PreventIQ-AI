import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  ShieldAlert,
  UploadCloud,
} from 'lucide-react';
import {
  DemoBanner,
  LoadingSkeleton,
  PageHeader,
  StatusBadge,
  TrustNote,
} from '../../components/common/UI';
import { apiDownload, apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';
import { formatDateTime, titleCase } from '../../utils/cn';

export function DataIntelligencePage() {
  const [params] = useSearchParams();
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [selectedAssetId, setSelectedAssetId] = useState(params.get('equipment') || '');
  const [batchName, setBatchName] = useState('');
  const [uploading, setUploading] = useState(false);
  const [validating, setValidating] = useState(false);
  const [uploadResult, setUploadResult] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [unitOverrides, setUnitOverrides] = useState<Record<string, string>>({});
  const [validationResult, setValidationResult] = useState<any>(null);

  const { data: assetsData } = useQuery({
    queryKey: ['assets-list-compact'],
    queryFn: () => apiRequest<{ items: Equipment[] }>('/assets?page_size=100'),
  });

  const { data: batchesData, isLoading: batchesLoading } = useQuery({
    queryKey: ['data-batches'],
    queryFn: () => apiRequest<{ items: any[] }>('/data/batches'),
  });

  const assets = assetsData?.items || [];
  const activeAssetId = selectedAssetId || assets[0]?.id || '';

  const handleFileUpload = async (file: File) => {
    if (!activeAssetId) {
      pushToast({ type: 'warning', title: 'Select equipment first', message: 'Choose a target asset before uploading.' });
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('equipment_id', activeAssetId);
      if (batchName.trim()) fd.append('batch_name', batchName.trim());
      fd.append('file', file);
      const res = await apiRequest<any>('/data/upload', { method: 'POST', body: fd });
      setUploadResult(res);
      setMapping(res.suggested_mapping || {});
      setUnitOverrides({});
      setStep(2);
      pushToast({ type: 'success', title: 'Dataset parsed', message: `${res.row_count} rows detected in ${res.filename}` });
    } catch (e: any) {
      pushToast({ type: 'error', title: 'Upload failed', message: e.message });
    } finally {
      setUploading(false);
    }
  };

  const handleValidateAndImport = async () => {
    if (!uploadResult?.batch_id) return;
    setValidating(true);
    try {
      const res = await apiRequest<any>('/data/validate', {
        method: 'POST',
        body: JSON.stringify({
          batch_id: uploadResult.batch_id,
          column_mapping: mapping,
          unit_overrides: unitOverrides,
          confirm_import: true,
        }),
      });
      setValidationResult(res);
      setStep(3);
      qc.invalidateQueries({ queryKey: ['data-batches'] });
      qc.invalidateQueries({ queryKey: ['assets'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      pushToast({
        type: res.status === 'abstain' ? 'warning' : 'success',
        title: `Data Trust: ${res.overall_trust_score}/100`,
        message: `Imported ${res.imported_rows} rows (${titleCase(res.status)}).`,
      });
    } catch (e: any) {
      pushToast({ type: 'error', title: 'Validation failed', message: e.message });
    } finally {
      setValidating(false);
    }
  };

  const inspectExistingValidation = async (batchId: string) => {
    try {
      const detail = await apiRequest<any>(`/data/batches/${batchId}`);
      if (detail.latest_validation_id) {
        const val = await apiRequest<any>(`/data/validation/${detail.latest_validation_id}`);
        setValidationResult({ ...val, validation_id: val.id });
        setStep(3);
      } else {
        pushToast({ type: 'info', title: 'No validation run yet', message: 'Upload & validate this dataset to generate trust metrics.' });
      }
    } catch (e: any) {
      pushToast({ type: 'error', title: 'Could not load validation', message: e.message });
    }
  };

  const batches = batchesData?.items || [];

  return (
    <div className="animate-fade-in">
      {batches.some((b) => b.is_demo) && <DemoBanner />}

      <PageHeader
        title="Data Intelligence"
        subtitle="16-step CSV / XLSX / JSON ingestion, canonical mapping, unit normalization, Data Trust scoring, and Sensor Trust diagnostics."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Data Intelligence' }]}
      />

      {/* Stepper */}
      <div className="mb-5 grid grid-cols-3 gap-3">
        {[
          [1, 'Select Asset & Upload'],
          [2, 'Preview, Map & Units'],
          [3, 'Validation & Sensor Trust'],
        ].map(([num, label]) => (
          <button
            key={String(num)}
            onClick={() => (num === 1 || (num === 2 && uploadResult) || (num === 3 && validationResult)) && setStep(num as 1 | 2 | 3)}
            className={`rounded-xl border px-4 py-3 text-left transition ${step === num ? 'border-[#00D5FF] bg-[#00D5FF]/10 text-white' : 'border-[#27354A] bg-[#151F31] text-[#9AAAC0]'}`}
          >
            <div className="font-mono text-[10px] font-bold text-[#00D5FF]">STAGE 0{num}</div>
            <div className="text-xs font-semibold">{label}</div>
          </button>
        ))}
      </div>

      {/* Stage 1: Upload */}
      {step === 1 && (
        <div className="pq-card p-6 mb-6">
          <div className="grid gap-4 sm:grid-cols-2 mb-5">
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Target Equipment Asset *</label>
              <select value={activeAssetId} onChange={(e) => setSelectedAssetId(e.target.value)} className="pq-input text-xs">
                {assets.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.asset_code} — {a.name} ({titleCase(a.equipment_type)})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Batch Label (optional)</label>
              <input value={batchName} onChange={(e) => setBatchName(e.target.value)} className="pq-input text-xs" placeholder="e.g., Dec Week 2 BMS Export" />
            </div>
          </div>

          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#27354A] bg-[#0B1220] px-6 py-12 text-center transition hover:border-[#00D5FF]/60 hover:bg-[#0E182B]">
            <UploadCloud className="mb-3 h-10 w-10 text-[#00D5FF]" />
            <div className="text-sm font-semibold text-white">
              {uploading ? 'Parsing uploaded dataset...' : 'Click to choose CSV, XLSX, or JSON sensor dataset'}
            </div>
            <p className="mt-1 text-xs text-[#9AAAC0]">
              Supports canonical HVAC channels: timestamp, asset_id, supply/return/outdoor temp, airflow, fan_power, valve_command/response, pressure_differential (+ extras). Max 20 MB.
            </p>
            <input
              type="file"
              accept=".csv,.xlsx,.xls,.json"
              className="hidden"
              disabled={uploading}
              onChange={(e) => e.target.files?.[0] && handleFileUpload(e.target.files[0])}
            />
          </label>
        </div>
      )}

      {/* Stage 2: Preview & Column Mapping */}
      {step === 2 && uploadResult && (
        <div className="space-y-5 mb-6">
          <div className="pq-card p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-white flex items-center gap-2">
                  <FileSpreadsheet className="h-4 w-4 text-[#00D5FF]" /> {uploadResult.filename}
                </h3>
                <p className="text-xs text-[#9AAAC0]">
                  {uploadResult.row_count} rows • {(uploadResult.file_size_bytes / 1024).toFixed(1)} KB • Format: {uploadResult.file_format.toUpperCase()} • Target: {uploadResult.asset_code}
                </p>
              </div>
              <button onClick={handleValidateAndImport} disabled={validating} className="pq-btn-primary text-xs">
                <CheckCircle2 className="h-4 w-4" /> {validating ? 'Validating & Importing...' : 'Run Validation & Confirm Import'}
              </button>
            </div>

            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {uploadResult.detected_columns.map((col: string) => {
                const target = mapping[col] || 'ignore';
                const units: string[] = uploadResult.canonical_units?.[target] || [];
                return (
                  <div key={col} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-3 text-xs">
                    <div className="mb-1.5 font-mono text-[#00E0B8] truncate" title={col}>{col}</div>
                    <select
                      value={target}
                      onChange={(e) => setMapping({ ...mapping, [col]: e.target.value })}
                      className="pq-input py-1.5 text-xs mb-1.5"
                    >
                      {uploadResult.canonical_targets.map((t: string) => (
                        <option key={t} value={t}>{t === 'ignore' ? 'Keep as Extra / Ignore' : t}</option>
                      ))}
                    </select>
                    {units.length > 0 && (
                      <select
                        value={unitOverrides[col] || units[0]}
                        onChange={(e) => setUnitOverrides({ ...unitOverrides, [col]: e.target.value })}
                        className="pq-input py-1 text-[11px]"
                      >
                        {units.map((u) => <option key={u} value={u}>Source unit: {u}</option>)}
                      </select>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          <div className="pq-card overflow-x-auto p-4">
            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#9AAAC0]">First Rows Preview</h4>
            <table className="w-full min-w-[720px] text-left font-mono text-[11px]">
              <thead className="border-b border-[#27354A] text-[#00D5FF]">
                <tr>
                  {uploadResult.detected_columns.slice(0, 10).map((c: string) => <th key={c} className="px-2.5 py-2">{c}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#27354A]/40 text-[#C7D3E3]">
                {uploadResult.preview_rows.slice(0, 6).map((row: any, ri: number) => (
                  <tr key={ri}>
                    {uploadResult.detected_columns.slice(0, 10).map((c: string) => (
                      <td key={c} className="px-2.5 py-1.5 whitespace-nowrap">{row[c] === null || row[c] === undefined ? 'NULL' : String(row[c]).slice(0, 26)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Stage 3: Validation Results & Sensor Trust Engine */}
      {step === 3 && validationResult && (
        <div className="space-y-5 mb-6">
          <div className="pq-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-lg font-bold text-white">Overall Data Trust: <span className="font-mono text-[#00D5FF]">{validationResult.overall_trust_score}/100</span></h3>
                  <StatusBadge status={validationResult.status} />
                </div>
                <p className="mt-1 font-mono text-[11px] text-[#9AAAC0]">
                  formula = 0.25·completeness + 0.25·validity + 0.20·consistency + 0.15·timeliness + 0.15·sensor_reliability
                </p>
              </div>
              <button
                onClick={() => apiDownload(`/data/validation/${validationResult.validation_id || validationResult.id}/download`, `validation_report.csv`)}
                className="pq-btn-secondary text-xs"
              >
                <Download className="h-3.5 w-3.5" /> Download CSV Report
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {[
                ['Completeness', validationResult.completeness_score],
                ['Validity', validationResult.validity_score],
                ['Consistency', validationResult.consistency_score],
                ['Timeliness', validationResult.timeliness_score],
                ['Sensor Trust', validationResult.sensor_reliability_score],
              ].map(([lbl, val]) => (
                <div key={String(lbl)} className="rounded-lg border border-[#27354A] bg-[#0F1826] p-3 text-center">
                  <div className="text-[11px] text-[#9AAAC0]">{lbl}</div>
                  <div className="mt-1 font-mono text-xl font-bold text-white">{Number(val).toFixed(1)}</div>
                </div>
              ))}
            </div>
            {validationResult.summary?.abstain_recommended && (
              <div className="mt-4 flex items-center gap-2 rounded-lg border border-[#FF5268]/40 bg-[#FF5268]/10 px-3 py-2 text-xs text-[#FF9AA8]">
                <ShieldAlert className="h-4 w-4 shrink-0" />
                Sensor data reliability is critically low. Downstream ML classification will abstain to prevent false alarms.
              </div>
            )}
          </div>

          {/* Sensor Trust Table */}
          <div className="pq-card overflow-x-auto p-4">
            <h4 className="mb-3 text-sm font-semibold text-white">Sensor Trust Engine Diagnostics</h4>
            <table className="w-full min-w-[720px] text-left text-xs">
              <thead className="border-b border-[#27354A] text-[11px] uppercase text-[#9AAAC0]">
                <tr>
                  <th className="px-3 py-2">Sensor</th>
                  <th className="px-3 py-2">Reliability</th>
                  <th className="px-3 py-2">Assessment</th>
                  <th className="px-3 py-2">Observed Issues</th>
                  <th className="px-3 py-2">Recommended Check</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#27354A]/60">
                {(validationResult.sensor_trust_report || []).map((s: any) => (
                  <tr key={s.sensor_name}>
                    <td className="px-3 py-2.5 font-medium text-white">{s.display_name} <span className="font-mono text-[10px] text-[#6B7F99]">({s.unit})</span></td>
                    <td className="px-3 py-2.5 font-mono text-[#00D5FF]">{s.reliability_score}/100</td>
                    <td className="px-3 py-2.5"><StatusBadge status={s.status} /></td>
                    <td className="px-3 py-2.5 text-[#C7D3E3]">{(s.observed_issues || []).join(' ')}</td>
                    <td className="px-3 py-2.5 text-[#9AAAC0]">{s.recommended_investigation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Issues Log */}
          <div className="pq-card overflow-x-auto p-4">
            <h4 className="mb-2 text-sm font-semibold text-white">Validation Issue Log ({(validationResult.issues || []).length} recorded — zero rows silently discarded)</h4>
            {(validationResult.issues || []).length === 0 ? (
              <p className="text-xs text-[#23C98A]">No invalid rows, spikes, or timestamp irregularities detected.</p>
            ) : (
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b border-[#27354A] text-[11px] text-[#9AAAC0]">
                  <tr><th className="px-2.5 py-2">Row</th><th className="px-2.5 py-2">Sensor</th><th className="px-2.5 py-2">Severity</th><th className="px-2.5 py-2">Action</th><th className="px-2.5 py-2">Explanation</th></tr>
                </thead>
                <tbody className="divide-y divide-[#27354A]/40">
                  {validationResult.issues.slice(0, 25).map((iss: any, i: number) => (
                    <tr key={i}>
                      <td className="px-2.5 py-1.5 font-mono text-[#9AAAC0]">{iss.row_index ?? '—'}</td>
                      <td className="px-2.5 py-1.5 font-mono text-[#00E0B8]">{iss.sensor_name || '—'}</td>
                      <td className="px-2.5 py-1.5"><StatusBadge status={iss.severity} /></td>
                      <td className="px-2.5 py-1.5 font-mono text-[11px]">{iss.action_taken}</td>
                      <td className="px-2.5 py-1.5 text-[#C7D3E3]">{iss.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {/* Existing Batches History */}
      <div className="pq-card overflow-x-auto p-5">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
            <Database className="h-4 w-4 text-[#00D5FF]" /> Stored Sensor Data Batches
          </h3>
        </div>
        {batchesLoading ? <LoadingSkeleton rows={3} /> : (
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="border-b border-[#27354A] text-[11px] uppercase text-[#9AAAC0]">
              <tr>
                <th className="px-3 py-2">Asset</th><th className="px-3 py-2">Batch Name</th><th className="px-3 py-2">Rows (Valid/Rej)</th>
                <th className="px-3 py-2">Trust</th><th className="px-3 py-2">Status</th><th className="px-3 py-2">Uploaded</th><th className="px-3 py-2 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#27354A]/60">
              {batches.map((b) => (
                <tr key={b.id} className="hover:bg-[#1B2940]/40">
                  <td className="px-3 py-2.5 font-mono text-[#00D5FF]">{b.asset_code} {b.is_demo && <span className="ml-1 rounded bg-[#FFB547]/15 px-1 text-[9px] text-[#FFB547]">DEMO</span>}</td>
                  <td className="px-3 py-2.5 text-white">{b.batch_name}</td>
                  <td className="px-3 py-2.5 font-mono text-[#9AAAC0]">{b.row_count} ({b.valid_row_count}/{b.rejected_row_count})</td>
                  <td className="px-3 py-2.5 font-mono text-[#00E0B8]">{b.data_trust_score ?? '—'}</td>
                  <td className="px-3 py-2.5"><StatusBadge status={b.status} /></td>
                  <td className="px-3 py-2.5 text-[#9AAAC0]">{formatDateTime(b.created_at)}</td>
                  <td className="px-3 py-2.5 text-right">
                    <button onClick={() => inspectExistingValidation(b.id)} className="text-xs text-[#00D5FF] hover:underline">View Validation</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <div className="mt-4">
          <TrustNote text="Data completeness, drift, flatline, spike, and cross-sensor checks run before any reading enters ML inference." />
        </div>
      </div>
    </div>
  );
}
