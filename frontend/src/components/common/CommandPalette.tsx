import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  ArrowRight,
  Bell,
  Bot,
  Box,
  CalendarClock,
  Cpu,
  Database,
  FileBarChart2,
  GitBranch,
  GraduationCap,
  LayoutDashboard,
  Search,
  Settings,
  ShieldCheck,
  Sliders,
  TrendingUp,
  Wrench,
} from 'lucide-react';
import type { Equipment } from '../../types';
import { cn } from '../../utils/cn';

interface PaletteItem {
  id: string;
  label: string;
  hint: string;
  group: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
}

const STATIC_COMMANDS: PaletteItem[] = [
  { id: 'cmd', label: 'Command Center', hint: 'Operational overview & KPIs', group: 'Navigate', to: '/app', icon: LayoutDashboard },
  { id: 'eq', label: 'Equipment Registry', hint: 'Manage AHUs, fans, valves & sensors', group: 'Navigate', to: '/app/equipment', icon: Cpu },
  { id: 'data', label: 'Data Intelligence', hint: '16-step CSV/XLSX/JSON upload & trust', group: 'Navigate', to: '/app/data', icon: Database },
  { id: 'iot', label: 'IoT Monitoring (ThingsBoard)', hint: 'Live device telemetry & webhooks', group: 'Navigate', to: '/app/iot', icon: Activity },
  { id: 'faults', label: 'Fault Intelligence', hint: 'Anomalies, SHAP & hypotheses', group: 'Navigate', to: '/app/faults', icon: Activity },
  { id: 'causal', label: 'Causal & Propagation Graph', hint: 'Bayesian DAG & NetworkX blast radius', group: 'Navigate', to: '/app/causal', icon: GitBranch },
  { id: 'fc', label: 'Forecasting Lab', hint: 'Trend baselines & honesty gate', group: 'Navigate', to: '/app/forecasting', icon: TrendingUp },
  { id: 'sim', label: 'Digital Twin Lab (3D)', hint: 'Component-aware AHU Twin, Fault Injection & Calibration', group: 'Navigate', to: '/app/simulator', icon: Box },
  { id: 'wi', label: 'Prevention What-If Lab', hint: 'Options A–E counterfactual comparison', group: 'Navigate', to: '/app/what-if', icon: Sliders },
  { id: 'plan', label: 'Action Planner (OR-Tools)', hint: 'Optimize & approve schedules', group: 'Navigate', to: '/app/planner', icon: CalendarClock },
  { id: 'ops', label: 'Maintenance Operations', hint: 'Work orders & technician outcomes', group: 'Navigate', to: '/app/operations', icon: Wrench },
  { id: 'ai', label: 'AI Maintenance Assistant', hint: 'Evidence-grounded Q&A', group: 'Navigate', to: '/app/assistant', icon: Bot },
  { id: 'rep', label: 'Reports & Audit', hint: 'Export PDF/CSV/XLSX & audit trail', group: 'Navigate', to: '/app/reports', icon: FileBarChart2 },
  { id: 'trust', label: 'Trust & Reliability Centre', hint: 'Model registry & drift monitoring', group: 'Navigate', to: '/app/trust', icon: ShieldCheck },
  { id: 'learn', label: 'AI Learning Center', hint: 'Feedback verification & promotion', group: 'Navigate', to: '/app/learning', icon: GraduationCap },
  { id: 'notif', label: 'Notifications', hint: 'Alerts & review triggers', group: 'Navigate', to: '/app/notifications', icon: Bell },
  { id: 'set', label: 'Settings & Demo Controls', hint: 'Integrations, RBAC & reset demo', group: 'Navigate', to: '/app/settings', icon: Settings },
];

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [query, setQuery] = useState('');
  const [activeIdx, setActiveIdx] = useState(0);

  const assetItems: PaletteItem[] = useMemo(() => {
    if (!open) return [];
    const cached = qc.getQueryData<{ items?: Equipment[] }>(['assets', '', '', '', 'asset_code']);
    const compact = qc.getQueryData<{ items?: Equipment[] }>(['assets-compact']);
    const list = cached?.items || compact?.items || [];
    return list.slice(0, 8).map((a) => ({
      id: `asset-${a.id}`,
      label: `${a.asset_code} — ${a.name}`,
      hint: `${a.building || 'Site'} • ${a.operating_status}`,
      group: 'Assets',
      to: `/app/equipment/${a.id}`,
      icon: Cpu,
    }));
  }, [open, qc]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const all = [...assetItems, ...STATIC_COMMANDS];
    if (!q) return all.slice(0, 14);
    return all.filter(
      (item) =>
        item.label.toLowerCase().includes(q) ||
        item.hint.toLowerCase().includes(q) ||
        item.group.toLowerCase().includes(q),
    );
  }, [query, assetItems]);

  useEffect(() => {
    setActiveIdx(0);
  }, [query, open]);

  useEffect(() => {
    if (!open) {
      setQuery('');
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setActiveIdx((i) => Math.min(filtered.length - 1, i + 1));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setActiveIdx((i) => Math.max(0, i - 1));
      } else if (e.key === 'Enter' && filtered[activeIdx]) {
        e.preventDefault();
        navigate(filtered[activeIdx].to);
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, filtered, activeIdx, navigate, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[90] flex items-start justify-center bg-[#03060D]/80 px-4 pt-[12vh] backdrop-blur-md"
      onClick={onClose}
    >
      <div
        className="pq-glass w-full max-w-xl overflow-hidden border-[#00D5FF]/35 shadow-2xl animate-fade-in"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 border-b border-[#27354A]/80 px-4 py-3.5">
          <Search className="h-4 w-4 text-[#00D5FF]" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to module, run simulator, or open asset..."
            className="flex-1 bg-transparent text-sm text-white placeholder-[#6B7F99] focus:outline-none"
          />
          <kbd className="rounded border border-[#27354A] bg-[#0B1220] px-1.5 py-0.5 font-mono text-[10px] text-[#9AAAC0]">
            ESC
          </kbd>
        </div>

        <div className="max-h-[380px] overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <div className="py-10 text-center text-xs text-[#9AAAC0]">No matching modules or equipment.</div>
          ) : (
            filtered.map((item, idx) => {
              const Icon = item.icon;
              const active = idx === activeIdx;
              return (
                <button
                  key={item.id}
                  onMouseEnter={() => setActiveIdx(idx)}
                  onClick={() => {
                    navigate(item.to);
                    onClose();
                  }}
                  className={cn(
                    'flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition',
                    active
                      ? 'border border-[#00D5FF]/35 bg-[#00D5FF]/10 text-white'
                      : 'border border-transparent text-[#C7D3E3] hover:bg-[#1B2940]/60',
                  )}
                >
                  <div className={cn('flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border', active ? 'border-[#00D5FF]/40 bg-[#00D5FF]/15 text-[#00D5FF]' : 'border-[#27354A] bg-[#0E1626] text-[#9AAAC0]')}>
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="truncate text-xs font-semibold">{item.label}</div>
                    <div className="truncate text-[11px] text-[#9AAAC0]">{item.hint}</div>
                  </div>
                  <span className="rounded bg-[#0B1220] px-1.5 py-0.5 font-mono text-[9.5px] uppercase text-[#6B7F99]">
                    {item.group}
                  </span>
                  {active && <ArrowRight className="h-3.5 w-3.5 text-[#00D5FF]" />}
                </button>
              );
            })
          )}
        </div>

        <div className="flex items-center justify-between border-t border-[#27354A]/70 bg-[#070C17]/80 px-4 py-2 text-[10px] text-[#6B7F99]">
          <div className="flex items-center gap-3">
            <span><kbd className="font-mono text-[#9AAAC0]">↑↓</kbd> navigate</span>
            <span><kbd className="font-mono text-[#9AAAC0]">↵</kbd> open</span>
          </div>
          <span className="font-mono text-[#00D5FF]/80">PREVENTIQ Command</span>
        </div>
      </div>
    </div>
  );
}
