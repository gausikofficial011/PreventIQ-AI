import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Box,
  CalendarCheck,
  CheckCircle2,
  Database,
  GitBranch,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  UserCheck,
  Zap,
} from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useAuthStore } from '../../stores/authStore';
import { useUIStore } from '../../stores/uiStore';

const SIX_ENGINES = [
  { icon: Database, tag: 'TRUST', title: 'Sensor Trust Engine', desc: 'Scores completeness, validity, consistency, timeliness, flatlining, spikes, and detrended drift before trusting any ML run.', span: 'lg:col-span-2' },
  { icon: Activity, tag: 'DETECT', title: 'Multi-Method Anomaly Engine', desc: 'Isolation Forest, Z-score, IQR, rolling deviation, domain rules & unknown-fault novelty gate.', span: '' },
  { icon: GitBranch, tag: 'REASON', title: 'Bayesian Causal Engine', desc: 'Evaluates competing fault hypotheses with supporting, contradicting & missing evidence plus NetworkX propagation.', span: '' },
  { icon: TrendingUp, tag: 'FORECAST', title: 'Uncertainty-Aware Forecasting', desc: 'OLS baselines with 90% PI and an honesty gate blocking unvalidated RUL or failure probability claims.', span: 'lg:col-span-2' },
  { icon: Box, tag: 'SIMULATE', title: 'Physics-Inspired 3D Twin Lab', desc: 'Interactive Three.js & 2D AHU simulation estimating ΔP, airflow, power, and directional CO₂ deltas.', span: '' },
  { icon: CalendarCheck, tag: 'OPTIMIZE', title: 'OR-Tools Prevention Optimizer', desc: 'CP-SAT scheduling respecting skills, criticality, and crew hours under mandatory human approval.', span: 'lg:col-span-2' },
];

const WORKFLOW_STEPS = [
  'Register Assets',
  'Ingest Sensors',
  'Validate Trust',
  'Detect Anomalies',
  'Causal Graph',
  'SHAP Explain',
  '3D Simulation',
  'OR-Tools Plan',
  'Human Approval',
  'Verified Learn',
];

export function LandingPage() {
  const navigate = useNavigate();
  const setAuth = useAuthStore((s) => s.setAuth);
  const pushToast = useUIStore((s) => s.pushToast);

  const launchDemo = async () => {
    try {
      const res = await apiRequest('/auth/demo-login', { method: 'POST' });
      setAuth(res.access_token, res.user);
      pushToast({
        type: 'info',
        title: 'Demonstration Workspace Loaded',
        message: 'Viewing synthetic HVAC records clearly marked as demo data.',
      });
      navigate('/app');
    } catch (e: any) {
      pushToast({ type: 'error', title: 'Could not launch demo', message: e.message });
    }
  };

  return (
    <div className="relative overflow-hidden">
      {/* Ambient Aurora Mesh */}
      <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
        <div className="animate-aurora absolute -top-40 left-[8%] h-[460px] w-[460px] rounded-full bg-[#00D5FF]/10 blur-[120px]" />
        <div className="animate-aurora absolute top-[14%] right-[6%] h-[420px] w-[420px] rounded-full bg-[#3578FF]/10 blur-[130px]" style={{ animationDelay: '3s' }} />
        <div className="animate-aurora absolute bottom-[-10%] left-[42%] h-[380px] w-[380px] rounded-full bg-[#00E0B8]/10 blur-[120px]" style={{ animationDelay: '6s' }} />
      </div>

      {/* 1. FLAGSHIP HERO */}
      <section className="relative pq-grid-bg border-b border-[#27354A]/70">
        <div className="mx-auto grid max-w-7xl gap-12 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:py-24">
          <div className="lg:col-span-6 animate-fade-in">
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-[#00D5FF]/35 bg-[#00D5FF]/[0.09] px-3.5 py-1.5 text-[10.5px] font-bold uppercase tracking-[0.14em] text-[#4DE2FF] shadow-[0_0_24px_-6px_rgba(0,213,255,0.45)]">
              <Sparkles className="h-3.5 w-3.5" /> From Equipment Failure to Intelligent Prevention
            </div>

            <h1 className="text-4xl font-extrabold leading-[1.04] tracking-[-0.03em] text-white sm:text-5xl lg:text-[58px]">
              Predict Failure.
              <br />
              <span className="pq-text-gradient">Understand Risk.</span>
              <br />
              Prevent Downtime.
            </h1>

            <p className="mt-6 max-w-xl text-[15.5px] leading-relaxed text-[#9DB4CF]">
              Transform raw equipment telemetry into explainable predictive intelligence, interactive 3D degradation simulations, and human-approved preventive decisions — engineered for commercial HVAC and Air Handling Units.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              <button onClick={launchDemo} className="pq-btn-primary px-6 py-3 text-sm">
                Explore the Platform <ArrowRight className="h-4 w-4" />
              </button>
              <Link to="/how-it-works" className="pq-btn-secondary px-6 py-3 text-sm">
                View How It Works
              </Link>
            </div>

            <div className="mt-8 grid grid-cols-3 gap-4 border-t border-[#27354A]/70 pt-6 max-w-md">
              {[
                ['30 Tables', 'RLS-Ready SQL'],
                ['6 Engines', 'SHAP • Bayes • OR'],
                ['Zero Fake', 'Honest AI Gate'],
              ].map(([big, sub]) => (
                <div key={big}>
                  <div className="font-mono text-base font-bold text-white">{big}</div>
                  <div className="text-[11px] text-[#7E96B5]">{sub}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Interactive Multi-Layer Mission Control Preview */}
          <div className="lg:col-span-6 relative">
            <div className="pointer-events-none absolute -inset-4 rounded-3xl bg-gradient-to-tr from-[#00D5FF]/15 via-transparent to-[#00E0B8]/10 blur-2xl" />
            <div className="pq-glass relative overflow-hidden p-5 sm:p-6">
              {/* Top scanline shimmer */}
              <div className="pointer-events-none absolute inset-x-0 top-0 h-[1.5px] overflow-hidden">
                <div className="animate-scan h-full w-1/3 bg-gradient-to-r from-transparent via-[#00D5FF] to-transparent" />
              </div>

              <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-[#27354A]/80 pb-3">
                <div className="flex items-center gap-2.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#00E8BD] animate-pulse-dot" />
                  <span className="font-mono text-xs font-semibold text-white">AHU-001 • Main Building Air Handler</span>
                </div>
                <span className="rounded-full border border-[#FFB547]/45 bg-[#FFB547]/10 px-2.5 py-0.5 text-[9.5px] font-bold tracking-wider text-[#FFC86E]">
                  DEMONSTRATION PREVIEW
                </span>
              </div>

              {/* Bento KPI Mini-Strip */}
              <div className="grid grid-cols-3 gap-3">
                <div className="rounded-xl border border-[#2A3B54]/80 bg-[#080F1D]/90 p-3">
                  <div className="text-[10px] uppercase tracking-wider text-[#7E96B5]">Data Trust</div>
                  <div className="mt-1 font-mono text-xl font-bold text-[#23C98A] tabular-nums">96.4</div>
                  <div className="mt-1.5 h-1 rounded-full bg-[#1C2A40]"><div className="h-1 w-[96%] rounded-full bg-[#23C98A]" /></div>
                </div>
                <div className="rounded-xl border border-[#2A3B54]/80 bg-[#080F1D]/90 p-3">
                  <div className="text-[10px] uppercase tracking-wider text-[#7E96B5]">Filter ΔP</div>
                  <div className="mt-1 font-mono text-xl font-bold text-[#FFB547] tabular-nums">342 Pa</div>
                  <div className="mt-1 text-[10px] font-mono text-[#FFC86E]">+194 vs base</div>
                </div>
                <div className="rounded-xl border border-[#FF5268]/35 bg-[#1D0F18]/75 p-3">
                  <div className="text-[10px] uppercase tracking-wider text-[#FF99A7]">Hypothesis</div>
                  <div className="mt-1 font-mono text-xs font-bold text-white">Filter Restr.</div>
                  <div className="mt-1 text-[10px] text-[#FFB5C0]">Verify required</div>
                </div>
              </div>

              {/* Animated Waveform Card */}
              <div className="mt-4 rounded-xl border border-[#2A3B54]/80 bg-[#060C18]/90 p-3.5">
                <div className="mb-1.5 flex items-center justify-between text-[10px] text-[#8EA3BF]">
                  <span>Differential Pressure Ramp — Isolation Forest + Domain Rules</span>
                  <span className="font-mono text-[#00D5FF]">SHAP Ready</span>
                </div>
                <svg viewBox="0 0 420 116" className="w-full">
                  <defs>
                    <linearGradient id="heroArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#00D5FF" stopOpacity="0.38" />
                      <stop offset="65%" stopColor="#00E0B8" stopOpacity="0.09" />
                      <stop offset="100%" stopColor="#00D5FF" stopOpacity="0" />
                    </linearGradient>
                  </defs>
                  <line x1="0" y1="30" x2="420" y2="30" stroke="#FF5268" strokeWidth="1" strokeDasharray="5 5" strokeOpacity="0.6" />
                  <text x="6" y="24" fill="#FF8596" fontSize="8.5" fontFamily="monospace">THRESHOLD 290 Pa</text>
                  <path d="M 0 92 C 65 90 105 88 150 78 S 240 54 295 40 S 365 24 420 16 L 420 116 L 0 116 Z" fill="url(#heroArea)" />
                  <path d="M 0 92 C 65 90 105 88 150 78 S 240 54 295 40 S 365 24 420 16" fill="none" stroke="#00D5FF" strokeWidth="2.5" strokeLinecap="round" />
                  <path d="M 295 40 S 365 24 420 16" fill="none" stroke="#FF5268" strokeWidth="2.5" strokeDasharray="6 4" className="animate-dash-flow" />
                  <circle cx="352" cy="27" r="7" fill="#FF5268" fillOpacity="0.24" />
                  <circle cx="352" cy="27" r="3.8" fill="#FF5268" />
                </svg>
              </div>

              {/* Competing Hypotheses Pills */}
              <div className="mt-3.5 space-y-2 rounded-xl border border-[#2A3B54]/70 bg-[#080F1D]/80 p-3">
                <div className="text-[9.5px] font-bold uppercase tracking-widest text-[#7E96B5]">Competing Bayesian Beliefs (Not Confirmed)</div>
                {[
                  ['Air-Filter Restriction', 78, '#FF5268'],
                  ['Abnormal Airflow', 14, '#FFB547'],
                  ['Sensor Malfunction', 8, '#00D5FF'],
                ].map(([name, pct, color]) => (
                  <div key={String(name)} className="flex items-center gap-2.5 text-[11px]">
                    <span className="w-36 truncate text-[#D3E1F2]">{name}</span>
                    <div className="h-1.5 flex-1 rounded-full bg-[#19263B]">
                      <div className="h-1.5 rounded-full" style={{ width: `${pct}%`, background: String(color) }} />
                    </div>
                    <span className="w-8 text-right font-mono text-[10.5px] text-white tabular-nums">{pct}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 2 & 3. PROBLEM vs SOLUTION */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="grid gap-6 md:grid-cols-2">
          <div className="pq-card border-[#FF5268]/25 p-7">
            <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl border border-[#FF5268]/35 bg-[#FF5268]/10 text-[#FF5268]">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <h2 className="text-xl font-bold text-white">The Problem With Reactive Maintenance</h2>
            <p className="mt-2 text-sm text-[#9AAAC0]">
              Traditional facilities run equipment until failure or service blindly on calendar intervals — ignoring sensor drift, hidden degradation, and escalating energy waste.
            </p>
            <ul className="mt-4 space-y-2 text-xs text-[#CBD7E6]">
              <li>• Unplanned downtime and emergency parts expediting</li>
              <li>• Black-box alarms triggered by faulty or flatlined sensors</li>
              <li>• Single-label guesses ignoring competing root causes</li>
              <li>• Fabricated “days to failure” estimates without validation</li>
            </ul>
          </div>
          <div className="pq-card border-[#00E0B8]/35 p-7 shadow-glow-teal">
            <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl border border-[#00E0B8]/35 bg-[#00E0B8]/10 text-[#00E0B8]">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h2 className="text-xl font-bold text-white">The PREVENTIQ AI Standard</h2>
            <p className="mt-2 text-sm text-[#9AAAC0]">
              A disciplined decision-intelligence platform separating sensor trust, anomaly detection, fault classification, causal reasoning, simulation, and human-approved actions.
            </p>
            <ul className="mt-4 space-y-2 text-xs text-[#CBD7E6]">
              <li>• Abstains automatically when sensor trust falls below threshold</li>
              <li>• Flags unknown operating patterns instead of forcing bad labels</li>
              <li>• Compares preventive What-If options before spending capital</li>
              <li>• Feeds verified technician outcomes into controlled offline learning</li>
            </ul>
          </div>
        </div>
      </section>

      {/* 4. SIX INTELLIGENCE ENGINES — BENTO GRID */}
      <section className="border-y border-[#27354A]/70 bg-[#070C17]/70">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
          <div className="mb-10 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="max-w-2xl">
              <div className="text-[11px] font-bold uppercase tracking-[0.18em] text-[#00D5FF]">Modular Intelligence Stack</div>
              <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-white">Six Intelligence Engines</h2>
              <p className="mt-2 text-sm text-[#9AAAC0]">Dedicated Python engines powered by Scikit-learn, XGBoost, SHAP, NetworkX, SciPy, and Google OR-Tools.</p>
            </div>
            <Link to="/engines" className="text-xs font-semibold text-[#00D5FF] hover:underline flex items-center gap-1">
              Explore full architecture <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {SIX_ENGINES.map((eng) => {
              const Icon = eng.icon;
              return (
                <div key={eng.title} className={`pq-card-hover p-6 ${eng.span}`}>
                  <div className="mb-4 flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#00D5FF]/30 bg-[#00D5FF]/10 text-[#00D5FF] shadow-[0_0_16px_-4px_rgba(0,213,255,0.45)]">
                      <Icon className="h-5 w-5" />
                    </div>
                    <span className="rounded-full border border-[#2A3B54] bg-[#0B1220] px-2.5 py-0.5 font-mono text-[9.5px] font-bold tracking-widest text-[#00E8BD]">
                      {eng.tag}
                    </span>
                  </div>
                  <h3 className="text-base font-bold text-white">{eng.title}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-[#9AAAC0]">{eng.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* 5. WORKFLOW RAIL */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="mb-9 text-center">
          <div className="text-[11px] font-bold uppercase tracking-[0.18em] text-[#00E8BD]">Closed-Loop Governance</div>
          <h2 className="mt-2 text-3xl font-bold text-white">End-to-End Preventive Intelligence Workflow</h2>
          <p className="mt-2 text-sm text-[#9AAAC0]">Every stage connects through persisted PostgreSQL / SQLAlchemy records and immutable audit logs.</p>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {WORKFLOW_STEPS.map((step, i) => (
            <div key={step} className="pq-card-hover p-4 text-center">
              <div className="font-mono text-xs font-bold text-[#00D5FF]">{String(i + 1).padStart(2, '0')}</div>
              <div className="mt-1.5 text-xs font-semibold text-white">{step}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 6–12. CAPABILITY PILLARS */}
      <section className="border-y border-[#27354A]/70 bg-[#070C17]/55">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 grid gap-4 md:grid-cols-3">
          {[
            { icon: CheckCircle2, title: 'Equipment Health Intelligence', desc: 'Transparent 4-dimension health scoring separating operational condition, data trust, fault evidence, and maintenance status.' },
            { icon: GitBranch, title: 'Fault & Causal Investigation', desc: 'Compares competing hypotheses using Bayesian posteriors, SHAP attributions, and NetworkX propagation blast radius.' },
            { icon: TrendingUp, title: 'Predictive Forecasting Honesty', desc: 'Displays trend baselines with 90% intervals and refuses to fabricate RUL days without verified failure history.' },
            { icon: Box, title: '3D Digital Twin Simulation', desc: 'Interactive Three.js 3D & 2D AHU representation modeling ΔP, airflow, power, and directional CO₂ impact.' },
            { icon: Zap, title: 'Preventive Optimization', desc: 'Prevention What-If Lab compares options A–E side by side; OR-Tools CP-SAT optimizes crew schedules.' },
            { icon: Lock, title: 'Security & Human Oversight', desc: '7-role server-enforced RBAC, org-isolated Supabase RLS, immutable audit trails, and zero autonomous shutdowns.' },
          ].map((c) => {
            const Icon = c.icon;
            return (
              <div key={c.title} className="pq-card p-5">
                <Icon className="mb-2.5 h-5 w-5 text-[#00E8BD]" />
                <h3 className="text-sm font-bold text-white">{c.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#9AAAC0]">{c.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* 13. FINAL CTA */}
      <section className="mx-auto max-w-5xl px-4 py-20 text-center sm:px-6">
        <div className="pq-glass border-[#00D5FF]/35 px-6 py-14 shadow-glow">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-[#00D5FF]/40 bg-[#00D5FF]/15 text-[#00D5FF]">
            <UserCheck className="h-6 w-6" />
          </div>
          <h2 className="text-3xl font-extrabold text-white">Ready to Move From Breakdown to Prevention?</h2>
          <p className="mx-auto mt-3 max-w-xl text-sm text-[#9AAAC0]">
            Launch the clearly labeled demonstration facility immediately, or create your own organization account to upload real HVAC sensor CSV, XLSX, or JSON datasets.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3.5">
            <button onClick={launchDemo} className="pq-btn-primary px-6 py-3">
              Load Demonstration Workspace <ArrowRight className="h-4 w-4" />
            </button>
            <Link to="/register" className="pq-btn-secondary px-6 py-3">
              <Lock className="h-4 w-4" /> Create Organization Account
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
