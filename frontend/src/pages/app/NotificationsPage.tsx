import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck } from 'lucide-react';
import { EmptyState, LoadingSkeleton, PageHeader, StatusBadge } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import { formatDateTime } from '../../utils/cn';

export function NotificationsPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);
  const [filter, setFilter] = useState<'all' | 'unread'>('all');

  const { data, isLoading } = useQuery({ queryKey: ['notifications-full'], queryFn: () => apiRequest<any>('/notifications') });

  const markMut = useMutation({
    mutationFn: (id: string) => apiRequest(`/notifications/${id}/read`, { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notifications-full'] });
      qc.invalidateQueries({ queryKey: ['notifications-badge'] });
    },
  });

  const markAllMut = useMutation({
    mutationFn: () => apiRequest('/notifications/read-all', { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notifications-full'] });
      qc.invalidateQueries({ queryKey: ['notifications-badge'] });
      pushToast({ type: 'success', title: 'All notifications marked read' });
    },
  });

  const items = (data?.items || []).filter((n: any) => (filter === 'unread' ? !n.is_read : true));

  return (
    <div className="animate-fade-in">
      <PageHeader
        title="Notifications"
        subtitle="Operational alerts for anomalies, data quality warnings, pending approvals, and technician feedback."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'Notifications' }]}
        actions={
          <button onClick={() => markAllMut.mutate()} className="pq-btn-secondary text-xs">
            <CheckCheck className="h-3.5 w-3.5" /> Mark All Read
          </button>
        }
      />

      <div className="mb-4 flex gap-2">
        <button onClick={() => setFilter('all')} className={`rounded-lg border px-3 py-1.5 text-xs ${filter === 'all' ? 'border-[#00D5FF] bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] text-[#9AAAC0]'}`}>All</button>
        <button onClick={() => setFilter('unread')} className={`rounded-lg border px-3 py-1.5 text-xs ${filter === 'unread' ? 'border-[#00D5FF] bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] text-[#9AAAC0]'}`}>Unread ({data?.unread_count || 0})</button>
      </div>

      {isLoading ? <LoadingSkeleton rows={4} /> : items.length === 0 ? (
        <EmptyState icon={Bell} title="No notifications here" description="Operational alerts will appear here when anomalies or data-quality issues arise." />
      ) : (
        <div className="space-y-2.5">
          {items.map((n: any) => (
            <div key={n.id} className={`pq-card flex flex-wrap items-start justify-between gap-3 p-4 ${!n.is_read ? 'border-[#00D5FF]/40 bg-[#132036]' : 'opacity-80'}`}>
              <div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={n.severity} />
                  <span className="text-sm font-semibold text-white">{n.title}</span>
                </div>
                <p className="mt-1 text-xs text-[#C7D3E3]">{n.message}</p>
                <div className="mt-1 font-mono text-[10px] text-[#6B7F99]">{formatDateTime(n.created_at)}</div>
              </div>
              {!n.is_read && (
                <button onClick={() => markMut.mutate(n.id)} className="text-xs text-[#00D5FF] hover:underline">Mark read</button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
