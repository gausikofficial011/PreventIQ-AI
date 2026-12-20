import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  Bell,
  Bot,
  Box,
  CalendarClock,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileBarChart2,
  GitBranch,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  Radio,
  Search,
  Settings,
  ShieldCheck,
  Sliders,
  TrendingUp,
  Wrench,
  X,
} from 'lucide-react';
import { BrandLogo } from '../components/common/UI';
import { CommandPalette } from '../components/common/CommandPalette';
import { apiRequest } from '../services/api';
import { useAuthStore } from '../stores/authStore';
import { useUIStore } from '../stores/uiStore';
import { cn, titleCase } from '../utils/cn';

const NAV_GROUPS = [
  {
    heading: 'Operations',
    items: [
      { label: 'Command Center', to: '/app', icon: LayoutDashboard, end: true },
      { label: 'Equipment Registry', to: '/app/equipment', icon: Cpu },
      { label: 'Data Intelligence', to: '/app/data', icon: Database },
      { label: 'IoT Monitoring', to: '/app/iot', icon: Radio },
      { label: 'Fault Intelligence', to: '/app/faults', icon: Activity },
      { label: 'Causal & Propagation', to: '/app/causal', icon: GitBranch },
    ],
  },
  {
    heading: 'Decision & Twin Labs',
    items: [
      { label: 'Forecasting Lab', to: '/app/forecasting', icon: TrendingUp },
      { label: 'Digital Twin Lab', to: '/app/simulator', icon: Box },
      { label: 'Prevention What-If', to: '/app/what-if', icon: Sliders },
      { label: 'Action Planner', to: '/app/planner', icon: CalendarClock },
      { label: 'Maintenance Ops', to: '/app/operations', icon: Wrench },
    ],
  },
  {
    heading: 'Intelligence & Governance',
    items: [
      { label: 'AI Assistant', to: '/app/assistant', icon: Bot },
      { label: 'Reports & Audit', to: '/app/reports', icon: FileBarChart2 },
      { label: 'Trust & Reliability', to: '/app/trust', icon: ShieldCheck },
      { label: 'AI Learning Center', to: '/app/learning', icon: GraduationCap },
      { label: 'Notifications', to: '/app/notifications', icon: Bell },
      { label: 'Settings', to: '/app/settings', icon: Settings },
    ],
  },
];

export function AppLayout() {
  const navigate = useNavigate();
  const { user, clearAuth } = useAuthStore();
  const { sidebarCollapsed, toggleSidebar, mobileNavOpen, setMobileNavOpen, pushToast } = useUIStore();
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const { data: notifData } = useQuery({
    queryKey: ['notifications-badge'],
    queryFn: () => apiRequest<{ unread_count: number }>('/notifications'),
    refetchInterval: 30000,
    enabled: !!user,
  });

  const unread = notifData?.unread_count || 0;

  const handleSignOut = async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' });
    } catch {
      // ignore transport errors
    }
    clearAuth();
    pushToast({ type: 'info', title: 'Signed out', message: 'Your session has ended safely.' });
    navigate('/login');
  };

  const renderSidebarContent = (mobile = false) => (
    <div className="flex h-full flex-col">
      <div className={cn('flex h-16 items-center border-b border-[#27354A]/70 px-4', sidebarCollapsed && !mobile ? 'justify-center' : 'justify-between')}>
        <Link to="/app" onClick={() => mobile && setMobileNavOpen(false)}>
          <BrandLogo compact={sidebarCollapsed && !mobile} />
        </Link>
        {mobile && (
          <button onClick={() => setMobileNavOpen(false)} className="rounded-lg p-1 text-[#9AAAC0] hover:text-white">
            <X className="h-5 w-5" />
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-2.5 py-4 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.heading}>
            {(!sidebarCollapsed || mobile) && (
              <div className="mb-1.5 px-2.5 text-[9.5px] font-bold uppercase tracking-[0.16em] text-[#5C7391]">
                {group.heading}
              </div>
            )}
            <nav className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => mobile && setMobileNavOpen(false)}
                    title={sidebarCollapsed && !mobile ? item.label : undefined}
                    className={({ isActive }) =>
                      cn(
                        'relative group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[12px] font-medium transition-all duration-150',
                        isActive
                          ? 'bg-gradient-to-r from-[#00D5FF]/15 via-[#00E0B8]/10 to-transparent text-[#E9FBFF] border border-[#00D5FF]/30 shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]'
                          : 'border border-transparent text-[#8EA3BF] hover:bg-[#162236]/80 hover:text-white',
                        sidebarCollapsed && !mobile && 'justify-center px-2',
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <span className="absolute -left-2.5 top-1.5 bottom-1.5 w-[3px] rounded-r-full bg-gradient-to-b from-[#00D5FF] to-[#00E8BD] shadow-[0_0_10px_#00D5FF]" />
                        )}
                        <Icon className={cn('h-4 w-4 shrink-0 transition', isActive ? 'text-[#00D5FF]' : 'text-[#7389A6] group-hover:text-[#00D5FF]/80')} />
                        {(!sidebarCollapsed || mobile) && (
                          <span className="flex-1 truncate">{item.label}</span>
                        )}
                        {(!sidebarCollapsed || mobile) && item.to === '/app/notifications' && unread > 0 && (
                          <span className="rounded-full bg-[#FF5268] px-1.5 py-0.5 font-mono text-[9.5px] font-bold text-white shadow-[0_0_10px_rgba(255,82,104,0.5)]">
                            {unread}
                          </span>
                        )}
                      </>
                    )}
                  </NavLink>
                );
              })}
            </nav>
          </div>
        ))}
      </div>

      <div className="border-t border-[#27354A]/70 p-3 space-y-2">
        {(!sidebarCollapsed || mobile) && (
          <div className="flex items-center justify-between rounded-lg border border-[#23C98A]/25 bg-[#23C98A]/[0.06] px-2.5 py-1.5 text-[10px]">
            <span className="flex items-center gap-1.5 font-medium text-[#4FE5AC]">
              <span className="h-1.5 w-1.5 rounded-full bg-[#23C98A] animate-pulse-dot" />
              Engine Online
            </span>
            <span className="font-mono text-[#7D93AF]">v1.0</span>
          </div>
        )}
        {!mobile && (
          <button
            onClick={toggleSidebar}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-[#27354A]/80 bg-[#0D1626]/90 py-1.5 text-[11px] text-[#8EA3BF] hover:border-[#00D5FF]/45 hover:text-white transition"
          >
            {sidebarCollapsed ? <ChevronRight className="h-4 w-4" /> : <><ChevronLeft className="h-3.5 w-3.5" /> Collapse</>}
          </button>
        )}
        <button
          onClick={handleSignOut}
          className={cn(
            'flex w-full items-center gap-2 rounded-lg border border-transparent px-2.5 py-2 text-xs text-[#8EA3BF] hover:border-[#FF5268]/35 hover:bg-[#FF5268]/10 hover:text-[#FF8D9D] transition',
            sidebarCollapsed && !mobile && 'justify-center',
          )}
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {(!sidebarCollapsed || mobile) && <span>Sign Out</span>}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#060A14] text-[#F4F7FC]">
      {/* Desktop sidebar */}
      <aside
        className={cn(
          'hidden lg:flex fixed inset-y-0 left-0 z-30 flex-col border-r border-[#27354A]/70 bg-[#070C17]/95 backdrop-blur-xl transition-all duration-200',
          sidebarCollapsed ? 'w-[70px]' : 'w-[248px]',
        )}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Mobile drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/75 backdrop-blur-sm" onClick={() => setMobileNavOpen(false)} />
          <aside className="relative z-10 w-[266px] border-r border-[#27354A] bg-[#070C17]">
            {renderSidebarContent(true)}
          </aside>
        </div>
      )}

      {/* Main content area */}
      <div className={cn('flex flex-1 flex-col min-w-0 transition-all duration-200', sidebarCollapsed ? 'lg:pl-[70px]' : 'lg:pl-[248px]')}>
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-[#27354A]/75 bg-[#070C17]/80 px-4 backdrop-blur-xl sm:px-6">
          <div className="pq-divider-glow pointer-events-none absolute inset-x-0 bottom-0 opacity-35" />
          <div className="flex items-center gap-3 flex-1 min-w-0">
            <button
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg border border-[#27354A] p-2 text-[#9AAAC0] lg:hidden"
              aria-label="Open Navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <button
              onClick={() => setPaletteOpen(true)}
              className="flex w-full max-w-md items-center justify-between gap-3 rounded-lg border border-[#2A3B54]/85 bg-[#0B1322]/85 px-3 py-1.5 text-xs text-[#7D93AF] shadow-inner transition hover:border-[#00D5FF]/45 hover:text-[#CFE4FA]"
            >
              <span className="flex items-center gap-2 truncate">
                <Search className="h-3.5 w-3.5 text-[#00D5FF]" />
                <span className="truncate">Search modules, equipment, or run simulator...</span>
              </span>
              <kbd className="hidden sm:inline rounded border border-[#27354A] bg-[#131F33] px-1.5 py-0.5 font-mono text-[10px] text-[#9AAAC0]">
                Ctrl K
              </kbd>
            </button>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {user?.is_demo_workspace && (
              <span className="hidden md:inline-flex items-center gap-1.5 rounded-full border border-[#FFB547]/40 bg-[#FFB547]/10 px-2.5 py-1 text-[10px] font-semibold tracking-wider text-[#FFC86E]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#FFB547]" />
                DEMO WORKSPACE
              </span>
            )}
            <Link
              to="/app/notifications"
              className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-[#2A3B54] bg-[#0D1626] text-[#9AAAC0] hover:border-[#00D5FF]/55 hover:text-white transition"
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unread > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#FF5268] px-1 font-mono text-[9px] font-bold text-white shadow-[0_0_8px_#FF5268]">
                  {unread}
                </span>
              )}
            </Link>
            <div className="hidden sm:flex items-center gap-2.5 rounded-lg border border-[#2A3B54] bg-[#0D1626]/90 px-3 py-1.5">
              <div className="flex h-6 w-6 items-center justify-center rounded-full bg-gradient-to-br from-[#00D5FF] to-[#3578FF] text-[10px] font-bold text-[#04101B] shadow-[0_0_10px_rgba(0,213,255,0.45)]">
                {(user?.full_name || 'U').slice(0, 1).toUpperCase()}
              </div>
              <div className="leading-tight">
                <div className="max-w-[140px] truncate text-xs font-semibold text-white">{user?.full_name}</div>
                <div className="text-[10px] text-[#00E8BD]">{titleCase(user?.role)}</div>
              </div>
            </div>
          </div>
        </header>

        <main className="relative flex-1 px-4 py-6 sm:px-6 lg:px-8 pq-ambient-bg min-w-0">
          <div className="mx-auto max-w-[1520px]">
            <Outlet />
          </div>
        </main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  );
}
