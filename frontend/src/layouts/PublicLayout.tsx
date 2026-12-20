import React, { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { BrandLogo } from '../components/common/UI';
import { useAuthStore } from '../stores/authStore';

const NAV_LINKS = [
  { label: 'Platform', to: '/platform' },
  { label: 'Features', to: '/features' },
  { label: 'Engines', to: '/engines' },
  { label: 'How It Works', to: '/how-it-works' },
  { label: 'Industries', to: '/industries' },
  { label: 'Security', to: '/security' },
  { label: 'Contact', to: '/contact' },
];

export function PublicLayout() {
  const [open, setOpen] = useState(false);
  const user = useAuthStore((s) => s.user);

  return (
    <div className="min-h-screen flex flex-col pq-ambient-bg text-[#F4F7FC]">
      <header className="sticky top-0 z-40 border-b border-[#27354A]/75 bg-[#060A14]/80 backdrop-blur-xl">
        <div className="pq-divider-glow pointer-events-none absolute inset-x-0 bottom-0 opacity-40" />
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <Link to="/" onClick={() => setOpen(false)}>
            <BrandLogo />
          </Link>

          <nav className="hidden lg:flex items-center gap-6">
            {NAV_LINKS.map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                className={({ isActive }) =>
                  `text-xs font-medium tracking-wide transition ${isActive ? 'text-[#00D5FF]' : 'text-[#9AAAC0] hover:text-white'}`
                }
              >
                {l.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden sm:flex items-center gap-2.5">
            {user ? (
              <Link to="/app" className="pq-btn-primary text-xs px-3.5 py-2">
                Open Command Center
              </Link>
            ) : (
              <>
                <Link to="/login" className="pq-btn-secondary text-xs px-3.5 py-2">
                  Sign In
                </Link>
                <Link to="/register" className="pq-btn-primary text-xs px-3.5 py-2">
                  Create Account
                </Link>
              </>
            )}
          </div>

          <button
            className="rounded-lg border border-[#27354A] p-2 text-[#9AAAC0] lg:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-label="Toggle Menu"
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {open && (
          <div className="border-t border-[#27354A] bg-[#0B1220] px-4 py-4 lg:hidden">
            <div className="flex flex-col gap-3">
              {NAV_LINKS.map((l) => (
                <Link key={l.to} to={l.to} onClick={() => setOpen(false)} className="text-sm text-[#9AAAC0] hover:text-white">
                  {l.label}
                </Link>
              ))}
              <div className="mt-2 flex gap-2">
                <Link to="/login" onClick={() => setOpen(false)} className="pq-btn-secondary flex-1 text-xs">
                  Sign In
                </Link>
                <Link to="/register" onClick={() => setOpen(false)} className="pq-btn-primary flex-1 text-xs">
                  Create Account
                </Link>
              </div>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-[#27354A]/80 bg-[#070B14]">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
          <div className="grid gap-8 md:grid-cols-4">
            <div>
              <BrandLogo />
              <p className="mt-3 text-xs leading-relaxed text-[#9AAAC0]">
                From Equipment Failure to Intelligent Prevention. Explainable predictive maintenance and human-supervised decision intelligence.
              </p>
            </div>
            <div>
              <div className="mb-3 text-xs font-semibold uppercase tracking-wider text-white">Platform</div>
              <ul className="space-y-2 text-xs text-[#9AAAC0]">
                <li><Link to="/platform" className="hover:text-[#00D5FF]">Platform Overview</Link></li>
                <li><Link to="/features" className="hover:text-[#00D5FF]">Features</Link></li>
                <li><Link to="/engines" className="hover:text-[#00D5FF]">Six Intelligence Engines</Link></li>
                <li><Link to="/how-it-works" className="hover:text-[#00D5FF]">How It Works</Link></li>
              </ul>
            </div>
            <div>
              <div className="mb-3 text-xs font-semibold uppercase tracking-wider text-white">Enterprise</div>
              <ul className="space-y-2 text-xs text-[#9AAAC0]">
                <li><Link to="/industries" className="hover:text-[#00D5FF]">Industry Applications</Link></li>
                <li><Link to="/security" className="hover:text-[#00D5FF]">Security &amp; Trust</Link></li>
                <li><Link to="/contact" className="hover:text-[#00D5FF]">Contact</Link></li>
                <li><Link to="/login" className="hover:text-[#00D5FF]">Sign In</Link></li>
              </ul>
            </div>
            <div>
              <div className="mb-3 text-xs font-semibold uppercase tracking-wider text-white">Responsible AI</div>
              <p className="text-xs leading-relaxed text-[#9AAAC0]">
                Never fabricates field measurements or RUL claims. Separates anomaly detection, hypotheses, forecasting, and recommendations with mandatory human approval.
              </p>
            </div>
          </div>
          <div className="mt-10 flex flex-col items-center justify-between gap-2 border-t border-[#27354A]/60 pt-6 text-[11px] text-[#6B7F99] sm:flex-row">
            <span>© {new Date().getFullYear()} PREVENTIQ AI. All rights reserved.</span>
            <span>Commercial HVAC &amp; AHU Edition • Open Architecture</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
