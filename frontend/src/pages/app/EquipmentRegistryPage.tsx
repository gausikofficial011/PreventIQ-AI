import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowUpRight, Cpu, Edit3, Plus, Search, Trash2 } from 'lucide-react';
import {
  DemoBanner,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  Modal,
  PageHeader,
  StatusBadge,
} from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';
import { titleCase } from '../../utils/cn';

const EQUIPMENT_TYPES = [
  'ahu', 'hvac_unit', 'cooling_coil', 'supply_fan', 'exhaust_fan',
  'control_valve', 'air_filter', 'temperature_sensor', 'pressure_sensor', 'airflow_sensor',
];

const EMPTY_FORM = {
  asset_code: '',
  name: '',
  equipment_type: 'ahu',
  manufacturer: '',
  model_number: '',
  serial_number: '',
  building: '',
  floor: '',
  room_or_zone: '',
  installation_date: '',
  commissioning_date: '',
  operating_hours: 0,
  rated_capacity: '',
  criticality: 'medium',
  maintenance_interval_days: 90,
  operating_status: 'operational',
  description: '',
};

export function EquipmentRegistryPage() {
  const [params] = useSearchParams();
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const [search, setSearch] = useState(params.get('search') || '');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [sortBy, setSortBy] = useState('asset_code');
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Equipment | null>(null);
  const [form, setForm] = useState<any>(EMPTY_FORM);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['assets', search, typeFilter, statusFilter, sortBy],
    queryFn: () => {
      const qs = new URLSearchParams();
      if (search.trim()) qs.set('search', search.trim());
      if (typeFilter) qs.set('equipment_type', typeFilter);
      if (statusFilter) qs.set('status', statusFilter);
      qs.set('sort_by', sortBy);
      return apiRequest<{ items: Equipment[]; total: number }>(`/assets?${qs.toString()}`);
    },
  });

  const saveMut = useMutation({
    mutationFn: (payload: any) =>
      editingId
        ? apiRequest(`/assets/${editingId}`, { method: 'PATCH', body: JSON.stringify(payload) })
        : apiRequest('/assets', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['assets'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      setModalOpen(false);
      setEditingId(null);
      setForm(EMPTY_FORM);
      pushToast({ type: 'success', title: editingId ? 'Equipment updated' : 'Equipment registered' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Save failed', message: e.message }),
  });

  const delMut = useMutation({
    mutationFn: (id: string) => apiRequest(`/assets/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['assets'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      setDeleteTarget(null);
      pushToast({ type: 'success', title: 'Equipment removed' });
    },
    onError: (e: Error) => pushToast({ type: 'error', title: 'Delete failed', message: e.message }),
  });

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (eq: Equipment) => {
    setEditingId(eq.id);
    setForm({
      asset_code: eq.asset_code,
      name: eq.name,
      equipment_type: eq.equipment_type,
      manufacturer: eq.manufacturer || '',
      model_number: eq.model_number || '',
      serial_number: eq.serial_number || '',
      building: eq.building || '',
      floor: eq.floor || '',
      room_or_zone: eq.room_or_zone || '',
      installation_date: eq.installation_date || '',
      commissioning_date: eq.commissioning_date || '',
      operating_hours: eq.operating_hours || 0,
      rated_capacity: eq.rated_capacity || '',
      criticality: eq.criticality,
      maintenance_interval_days: eq.maintenance_interval_days || 90,
      operating_status: eq.operating_status,
      description: eq.description || '',
    });
    setModalOpen(true);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) {
      pushToast({ type: 'warning', title: 'Name required', message: 'Enter an equipment display name.' });
      return;
    }
    const payload = {
      ...form,
      asset_code: form.asset_code?.trim() || undefined,
      operating_hours: Number(form.operating_hours) || 0,
      maintenance_interval_days: Number(form.maintenance_interval_days) || 90,
    };
    saveMut.mutate(payload);
  };

  const items = data?.items || [];

  return (
    <div className="animate-fade-in">
      {items.some((a) => a.is_demo) && <DemoBanner />}
      <PageHeader
        title="Equipment Registry"
        subtitle="Manage commercial HVAC units, Air Handling Units, fans, coils, valves, and sensors with unique asset codes."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Equipment Registry' }]}
        actions={
          <button onClick={openCreate} className="pq-btn-primary text-xs">
            <Plus className="h-4 w-4" /> Register Equipment
          </button>
        }
      />

      {/* Filter Bar */}
      <div className="pq-card mb-5 grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#6B7F99]" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search ID, name, building..." className="pq-input pl-9 text-xs" />
        </div>
        <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="pq-input text-xs">
          <option value="">All Equipment Types</option>
          {EQUIPMENT_TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="pq-input text-xs">
          <option value="">All Statuses</option>
          {['operational', 'attention', 'degraded', 'critical', 'maintenance', 'offline'].map((s) => (
            <option key={s} value={s}>{titleCase(s)}</option>
          ))}
        </select>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="pq-input text-xs">
          <option value="asset_code">Sort: Asset ID</option>
          <option value="health_score">Sort: Health Score</option>
          <option value="data_trust_score">Sort: Data Trust</option>
          <option value="operating_hours">Sort: Operating Hours</option>
        </select>
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={5} />
      ) : error ? (
        <ErrorState message={(error as Error).message} onRetry={() => refetch()} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Cpu}
          title="No equipment matches your view"
          description="Register an AHU, fan, coil, valve, or sensor to start monitoring and uploading telemetry."
          action={<button onClick={openCreate} className="pq-btn-primary text-xs"><Plus className="h-4 w-4" /> Add Equipment</button>}
        />
      ) : (
        <div className="pq-card overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-xs">
            <thead className="border-b border-[#27354A] bg-[#0E1626] text-[11px] uppercase tracking-wider text-[#9AAAC0]">
              <tr>
                <th className="px-4 py-3">Asset ID</th>
                <th className="px-4 py-3">Equipment Name</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Health</th>
                <th className="px-4 py-3">Data Trust</th>
                <th className="px-4 py-3">Criticality</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#27354A]/60">
              {items.map((eq) => (
                <tr key={eq.id} className="hover:bg-[#1B2940]/45 transition">
                  <td className="px-4 py-3 font-mono font-semibold text-[#00D5FF]">
                    <Link to={`/app/equipment/${eq.id}`} className="hover:underline">{eq.asset_code}</Link>
                    {eq.is_demo && <span className="ml-1.5 rounded bg-[#FFB547]/15 px-1 py-0.5 text-[9px] text-[#FFB547]">DEMO</span>}
                  </td>
                  <td className="px-4 py-3 font-medium text-white">{eq.name}</td>
                  <td className="px-4 py-3 text-[#9AAAC0]">{titleCase(eq.equipment_type)}</td>
                  <td className="px-4 py-3 text-[#9AAAC0]">{[eq.building, eq.floor].filter(Boolean).join(' • ') || '—'}</td>
                  <td className="px-4 py-3"><StatusBadge status={eq.operating_status} /></td>
                  <td className="px-4 py-3 font-mono text-white">{eq.health_score !== null && eq.health_score !== undefined ? `${eq.health_score.toFixed(1)}` : '—'}</td>
                  <td className="px-4 py-3 font-mono text-[#00E0B8]">{eq.data_trust_score !== null && eq.data_trust_score !== undefined ? `${eq.data_trust_score.toFixed(1)}` : '—'}</td>
                  <td className="px-4 py-3"><StatusBadge status={eq.criticality} /></td>
                  <td className="px-4 py-3">
                    <div className="flex items-center justify-end gap-1.5">
                      <Link to={`/app/equipment/${eq.id}`} className="rounded-lg border border-[#27354A] p-1.5 text-[#00D5FF] hover:border-[#00D5FF]" title="Intelligence Profile">
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                      <button onClick={() => openEdit(eq)} className="rounded-lg border border-[#27354A] p-1.5 text-[#9AAAC0] hover:text-white" title="Edit">
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                      <button onClick={() => setDeleteTarget(eq)} className="rounded-lg border border-[#27354A] p-1.5 text-[#FF8596] hover:border-[#FF5268]" title="Delete">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal open={modalOpen} title={editingId ? 'Edit Equipment Asset' : 'Register New Equipment'} onClose={() => setModalOpen(false)} wide>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Equipment ID (auto if blank)</label>
              <input value={form.asset_code} onChange={(e) => setForm({ ...form, asset_code: e.target.value })} disabled={!!editingId} className="pq-input font-mono text-xs" placeholder="AHU-004" />
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs text-[#9AAAC0]">Equipment Name *</label>
              <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="pq-input text-xs" placeholder="East Wing Rooftop AHU" required />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Type</label>
              <select value={form.equipment_type} onChange={(e) => setForm({ ...form, equipment_type: e.target.value })} className="pq-input text-xs">
                {EQUIPMENT_TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Criticality</label>
              <select value={form.criticality} onChange={(e) => setForm({ ...form, criticality: e.target.value })} className="pq-input text-xs">
                <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Operating Status</label>
              <select value={form.operating_status} onChange={(e) => setForm({ ...form, operating_status: e.target.value })} className="pq-input text-xs">
                {['operational', 'attention', 'degraded', 'critical', 'maintenance', 'offline'].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}
              </select>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Manufacturer</label><input value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} className="pq-input text-xs" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Model Number</label><input value={form.model_number} onChange={(e) => setForm({ ...form, model_number: e.target.value })} className="pq-input text-xs" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Serial Number</label><input value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} className="pq-input text-xs" /></div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Building</label><input value={form.building} onChange={(e) => setForm({ ...form, building: e.target.value })} className="pq-input text-xs" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Floor</label><input value={form.floor} onChange={(e) => setForm({ ...form, floor: e.target.value })} className="pq-input text-xs" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Room / Zone</label><input value={form.room_or_zone} onChange={(e) => setForm({ ...form, room_or_zone: e.target.value })} className="pq-input text-xs" /></div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Operating Hours</label><input type="number" min={0} value={form.operating_hours} onChange={(e) => setForm({ ...form, operating_hours: e.target.value })} className="pq-input text-xs" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Rated Capacity</label><input value={form.rated_capacity} onChange={(e) => setForm({ ...form, rated_capacity: e.target.value })} className="pq-input text-xs" placeholder="12,000 CFM" /></div>
            <div><label className="mb-1 block text-xs text-[#9AAAC0]">Maint. Interval (Days)</label><input type="number" min={1} value={form.maintenance_interval_days} onChange={(e) => setForm({ ...form, maintenance_interval_days: e.target.value })} className="pq-input text-xs" /></div>
          </div>
          <div><label className="mb-1 block text-xs text-[#9AAAC0]">Description</label><textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="pq-input text-xs" /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="pq-btn-secondary text-xs">Cancel</button>
            <button type="submit" disabled={saveMut.isPending} className="pq-btn-primary text-xs">{saveMut.isPending ? 'Saving...' : editingId ? 'Save Changes' : 'Register Equipment'}</button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal open={!!deleteTarget} title="Confirm Equipment Removal" onClose={() => setDeleteTarget(null)}>
        <p className="text-sm text-[#C7D3E3]">
          Are you sure you want to delete <strong className="font-mono text-white">{deleteTarget?.asset_code}</strong> ({deleteTarget?.name})? This permanently removes associated readings and analyses.
        </p>
        <div className="mt-5 flex justify-end gap-2">
          <button onClick={() => setDeleteTarget(null)} className="pq-btn-secondary text-xs">Cancel</button>
          <button onClick={() => deleteTarget && delMut.mutate(deleteTarget.id)} disabled={delMut.isPending} className="pq-btn-danger text-xs">
            {delMut.isPending ? 'Deleting...' : 'Confirm Delete'}
          </button>
        </div>
      </Modal>
    </div>
  );
}
