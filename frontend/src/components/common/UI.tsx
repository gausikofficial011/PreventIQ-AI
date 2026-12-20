import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ChevronRight,
  Info,
  Loader2,
  RefreshCw,
  ShieldCheck,
  X,
} from 'lucide-react';
import { cn, titleCase } from '../../utils/cn';

/* ---------- Brand Logo ---------- */
export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5 select-none group">
      <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#00D5FF] via-[#3578FF] to-[#00E0B8] p-[1.5px] shadow-[0_0_24px_-4px_rgba(0,213,255,0.5)] transition group-hover:shadow-[0_0_28px_-2px_rgba(0,224,184,0.65)]">
        <div className="flex h-full w-full items-center justify-center rounded-[10.5px] bg-[#070E1C]">
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none">
            <path d="M12 2.2L20.4 7V17L12 21.8L3.6 17V7L12 2.2Z" stroke="#00D5FF" strokeWidth="1.5" strokeOpacity="0.9" />
            <path d="M7.2 13.8L10 10.6L12.6 13.2L16.8 8.2" stroke="#00E8BD" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx="16.8" cy="8.2" r="1.7" fill="#00D5FF" />
          </svg>
        </div>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-[13.5px] font-extrabold tracking-[0.09em] text-white">
            PREVENTIQ <span className="pq-text-gradient">AI</span>
          </div>
          <div className="text-[9.5px] font-medium uppercase tracking-[0.14em] text-[#7E96B5]">
            Decision Intelligence
          </div>
        </div>
      )}
    </div>
  );
}

/* ---------- Animated KPI Counter ---------- */
export function AnimatedNumber({ value, suffix = '', decimals = 0 }: { value: number; suffix?: string; decimals?: number }) {
  const [display, setDisplay] = useState(0);
  useEffect(() => {
    const start = performance.now();
    const dur = 520;
    const from = display;
    const target = Number.isFinite(value) ? value : 0;
    let raf = 0;
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(from + (target - from) * eased);
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  return (
    <span className="tabular-nums">
      {decimals > 0 ? display.toFixed(decimals) : Math.round(display).toLocaleString()}
      {suffix}
    </span>
  );
}

/* ---------- Radial Health Gauge ---------- */
export function HealthRing({
  value,
  size = 92,
  stroke = 7,
  color = '#00E0B8',
  label,
}: {
  value: number;
  size?: number;
  stroke?: number;
  color?: string;
  label?: string;
}) {
  const pct = Math.max(0, Math.min(100, value));
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - pct / 100);
  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgba(45,64,92,0.55)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          style={{ transition: 'stroke-dashoffset 680ms cubic-bezier(0.22, 1, 0.36, 1)', filter: `drop-shadow(0 0 6px ${color}80)` }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center leading-none">
        <span className="font-mono text-base font-bold text-white tabular-nums">{pct.toFixed(0)}</span>
        {label && <span className="mt-0.5 text-[9px] uppercase tracking-wider text-[#9AAAC0]">{label}</span>}
      </div>
    </div>
  );
}

/* ---------- MetricCard with optional sparkline & glowing top accent ---------- */
export function MetricCard({
  label,
  value,
  sublabel,
  icon: Icon,
  accent = 'cyan',
  decimals = 0,
  suffix = '',
  sparkline,
}: {
  label: string;
  value: number | null | undefined;
  sublabel?: string;
  icon: React.ComponentType<{ className?: string }>;
  accent?: 'cyan' | 'teal' | 'blue' | 'green' | 'amber' | 'red';
  decimals?: number;
  suffix?: string;
  sparkline?: number[];
}) {
  const accentMap = {
    cyan: { box: 'text-[#00D5FF] bg-[#00D5FF]/10 border-[#00D5FF]/30 shadow-[0_0_16px_-4px_rgba(0,213,255,0.45)]', hex: '#00D5FF', line: 'rgba(0,213,255,0.6)' },
    teal: { box: 'text-[#00E8BD] bg-[#00E8BD]/10 border-[#00E8BD]/30 shadow-[0_0_16px_-4px_rgba(0,232,189,0.45)]', hex: '#00E8BD', line: 'rgba(0,232,189,0.6)' },
    blue: { box: 'text-[#73A8FF] bg-[#3578FF]/15 border-[#3578FF]/30 shadow-[0_0_16px_-4px_rgba(53,120,255,0.45)]', hex: '#5D98FF', line: 'rgba(93,152,255,0.6)' },
    green: { box: 'text-[#23C98A] bg-[#23C98A]/10 border-[#23C98A]/30 shadow-[0_0_16px_-4px_rgba(35,201,138,0.45)]', hex: '#23C98A', line: 'rgba(35,201,138,0.6)' },
    amber: { box: 'text-[#FFB547] bg-[#FFB547]/10 border-[#FFB547]/30 shadow-[0_0_16px_-4px_rgba(255,181,71,0.4)]', hex: '#FFB547', line: 'rgba(255,181,71,0.6)' },
    red: { box: 'text-[#FF5F75] bg-[#FF5268]/15 border-[#FF5268]/35 shadow-[0_0_16px_-4px_rgba(255,82,104,0.45)]', hex: '#FF5268', line: 'rgba(255,82,104,0.65)' },
  }[accent];

  let sparkPath = '';
  if (sparkline && sparkline.length >= 2) {
    const min = Math.min(...sparkline);
    const max = Math.max(...sparkline);
    const span = Math.max(max - min, 1);
    sparkPath = sparkline
      .map((v, i) => {
        const x = (i / (sparkline.length - 1)) * 78;
        const y = 20 - ((v - min) / span) * 16;
        return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
      })
      .join(' ');
  }

  return (
    <div
      className="pq-card-hover pq-kpi-top-line p-4"
      style={{ ['--accent-line' as string]: accentMap.line }}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11.5px] font-medium text-[#92A7C3]">{label}</span>
        <div className={cn('flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border', accentMap.box)}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
      <div className="mt-2.5 flex items-end justify-between gap-2">
        <div className="font-mono text-[26px] font-bold leading-none tracking-tight text-[#F4F7FC] tabular-nums">
          {value === null || value === undefined ? '—' : <AnimatedNumber value={value} decimals={decimals} suffix={suffix} />}
        </div>
        {sparkPath && (
          <svg viewBox="0 0 80 24" className="h-6 w-20 shrink-0 overflow-visible opacity-90">
            <path d={sparkPath} fill="none" stroke={accentMap.hex} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </div>
      {sublabel && <div className="mt-2 text-[10.5px] text-[#7D93AF]">{sublabel}</div>}
    </div>
  );
}

/* ---------- PageHeader & Breadcrumbs ---------- */
export function PageHeader({
  title,
  subtitle,
  breadcrumbs,
  actions,
  badge,
}: {
  title: string;
  subtitle?: string;
  breadcrumbs?: { label: string; to?: string }[];
  actions?: React.ReactNode;
  badge?: React.ReactNode;
}) {
  return (
    <div className="mb-6 animate-fade-in">
      {breadcrumbs && breadcrumbs.length > 0 && (
        <nav className="mb-2 flex items-center gap-1 text-[11px] font-medium text-[#7D93AF]">
          {breadcrumbs.map((b, i) => (
            <React.Fragment key={b.label}>
              {i > 0 && <ChevronRight className="h-3 w-3 opacity-50" />}
              {b.to ? (
                <Link to={b.to} className="hover:text-[#00D5FF] transition">
                  {b.label}
                </Link>
              ) : (
                <span className="text-[#D4E2F4]">{b.label}</span>
              )}
            </React.Fragment>
          ))}
        </nav>
      )}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-white sm:text-[30px] sm:leading-tight">{title}</h1>
            {badge}
          </div>
          {subtitle && <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-[#9AAAC0]">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      <div className="pq-divider-glow mt-4 opacity-50" />
    </div>
  );
}

/* ---------- Badges ---------- */
export function StatusBadge({ status }: { status: string | null | undefined }) {
  const s = (status || 'unknown').toLowerCase();
  const styles: Record<string, string> = {
    operational: 'border-[#23C98A]/40 bg-[#23C98A]/10 text-[#3FE0A3]',
    healthy: 'border-[#23C98A]/40 bg-[#23C98A]/10 text-[#3FE0A3]',
    trusted: 'border-[#23C98A]/40 bg-[#23C98A]/10 text-[#3FE0A3]',
    passed: 'border-[#23C98A]/40 bg-[#23C98A]/10 text-[#3FE0A3]',
    completed: 'border-[#23C98A]/40 bg-[#23C98A]/10 text-[#3FE0A3]',
    approved: 'border-[#00E0B8]/40 bg-[#00E0B8]/10 text-[#2AF0CC]',
    active: 'border-[#00D5FF]/45 bg-[#00D5FF]/10 text-[#3EE0FF]',
    verified: 'border-[#23C98A]/40 bg-[#23C98A]/10 text-[#3FE0A3]',
    attention: 'border-[#FFB547]/45 bg-[#FFB547]/10 text-[#FFC76B]',
    degraded: 'border-[#FFB547]/45 bg-[#FFB547]/10 text-[#FFC76B]',
    caution: 'border-[#FFB547]/45 bg-[#FFB547]/10 text-[#FFC76B]',
    warning: 'border-[#FFB547]/45 bg-[#FFB547]/10 text-[#FFC76B]',
    passed_with_warnings: 'border-[#FFB547]/45 bg-[#FFB547]/10 text-[#FFC76B]',
    pending_review: 'border-[#FFB547]/45 bg-[#FFB547]/10 text-[#FFC76B]',
    scheduled: 'border-[#3578FF]/45 bg-[#3578FF]/10 text-[#80B0FF]',
    candidate: 'border-[#7C5CFF]/45 bg-[#7C5CFF]/10 text-[#C1B0FF]',
    critical: 'border-[#FF5268]/50 bg-[#FF5268]/15 text-[#FF8797]',
    high: 'border-[#FF5268]/40 bg-[#FF5268]/10 text-[#FF8F9E]',
    unreliable: 'border-[#FF5268]/50 bg-[#FF5268]/15 text-[#FF8797]',
    abstain: 'border-[#FF5268]/50 bg-[#FF5268]/15 text-[#FF8797]',
    abstained_low_trust: 'border-[#FF5268]/50 bg-[#FF5268]/15 text-[#FF8797]',
    rejected: 'border-[#FF5268]/40 bg-[#FF5268]/10 text-[#FF8F9E]',
    failed: 'border-[#FF5268]/50 bg-[#FF5268]/15 text-[#FF8797]',
    medium: 'border-[#FFB547]/40 bg-[#FFB547]/10 text-[#FFC76B]',
    low: 'border-[#3578FF]/40 bg-[#3578FF]/10 text-[#80B0FF]',
    unverified: 'border-[#9AAAC0]/35 bg-[#9AAAC0]/10 text-[#B4C3D8]',
    info_requested: 'border-[#00D5FF]/40 bg-[#00D5FF]/10 text-[#3EE0FF]',
  };
  return (
    <span className={cn('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10.5px] font-semibold tracking-wide whitespace-nowrap', styles[s] || 'border-[#27354A] bg-[#1B2940] text-[#9AAAC0]')}>
      <span className={cn('h-1.5 w-1.5 rounded-full bg-current', (s === 'critical' || s === 'active') && 'animate-pulse-dot')} />
      {titleCase(status)}
    </span>
  );
}

export function DemoBanner({ label = 'DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS' }: { label?: string }) {
  return (
    <div className="relative mb-5 overflow-hidden rounded-xl border border-[#FFB547]/35 bg-gradient-to-r from-[#FFB547]/15 via-[#FFB547]/10 to-transparent px-4 py-2.5 text-xs text-[#FFE0A6]">
      <div className="flex items-center gap-2.5">
        <AlertTriangle className="h-4 w-4 shrink-0 text-[#FFB547]" />
        <span className="font-semibold tracking-wide">{label}</span>
        <span className="hidden text-[#FFE0A6]/75 md:inline">
          — Synthetic profiles are strictly isolated from customer field measurements.
        </span>
      </div>
    </div>
  );
}

/* ---------- States ---------- */
export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-14 rounded-xl border border-[#27354A]/60 bg-[#121C2E]/70" />
      ))}
    </div>
  );
}

export function LoadingSpinner({ label = 'Loading intelligence data...' }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-sm text-[#9AAAC0]">
      <div className="relative flex h-11 w-11 items-center justify-center rounded-xl border border-[#00D5FF]/35 bg-[#00D5FF]/10">
        <Loader2 className="h-5 w-5 animate-spin text-[#00D5FF]" />
      </div>
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({
  icon: Icon = Info,
  title,
  description,
  action,
}: {
  icon?: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="pq-card flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl border border-[#00D5FF]/30 bg-[#00D5FF]/10 text-[#00D5FF] shadow-glow">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-base font-semibold text-[#F4F7FC]">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-[#9AAAC0]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-xl border border-[#FF5268]/40 bg-[#FF5268]/10 p-5 text-sm text-[#FFD2D8]">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#FF5268]" />
        <div className="flex-1">
          <div className="font-semibold text-white">Unable to complete request</div>
          <p className="mt-1 opacity-90">{message}</p>
          {onRetry && (
            <button onClick={onRetry} className="pq-btn-secondary mt-3 py-1.5 text-xs">
              <RefreshCw className="h-3.5 w-3.5" /> Retry
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

/* ---------- Modal ---------- */
export function Modal({
  open,
  title,
  onClose,
  children,
  wide = false,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  wide?: boolean;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#030712]/80 p-4 backdrop-blur-md">
      <div className={cn('pq-glass w-full max-h-[90vh] overflow-y-auto border-[#00D5FF]/35 shadow-2xl animate-fade-in', wide ? 'max-w-3xl' : 'max-w-lg')}>
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-[#27354A] bg-[#0F182A]/95 px-5 py-3.5 backdrop-blur-md">
          <h3 className="text-base font-semibold text-white">{title}</h3>
          <button onClick={onClose} className="rounded-lg p-1 text-[#9AAAC0] hover:bg-[#1B2940] hover:text-white">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function TrustNote({ text }: { text: string }) {
  return (
    <div className="flex items-start gap-2.5 rounded-lg border border-[#00D5FF]/20 bg-[#00D5FF]/[0.05] px-3 py-2 text-xs text-[#9DB4CF]">
      <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#00D5FF]" />
      <span>{text}</span>
    </div>
  );
}
