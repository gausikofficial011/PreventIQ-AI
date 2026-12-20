import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  Building2,
  CheckCircle2,
  Cpu,
  Database,
  Factory,
  GitBranch,
  Lock,
  Mail,
  Send,
  ShieldCheck,
  Sliders,
  TrendingUp,
} from 'lucide-react';
import { useUIStore } from '../../stores/uiStore';

function MarketingShell({ eyebrow, title, subtitle, children }: { eyebrow: string; title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6 animate-fade-in">
      <div className="mb-10 max-w-3xl">
        <div className="text-xs font-semibold uppercase tracking-widest text-[#00D5FF]">{eyebrow}</div>
        <h1 className="mt-2 text-3xl font-extrabold text-white sm:text-4xl">{title}</h1>
        <p className="mt-3 text-sm leading-relaxed text-[#9AAAC0]">{subtitle}</p>
      </div>
      {children}
    </div>
  );
}

export function PlatformPage() {
  return (
    <MarketingShell
      eyebrow="Platform Overview"
      title="Enterprise Reliability Engineering Without Black-Box Guesswork"
      subtitle="PREVENTIQ AI unites industrial IoT ingestion, statistical validation, explainable machine learning, physics-inspired simulation, and human-supervised maintenance operations inside one traceable workspace."
    >
      <div className="grid gap-5 md:grid-cols-3">
        {[
          { t: 'Modular Full-Stack Architecture', d: 'React + TypeScript + Vite frontend paired with FastAPI, SQLAlchemy 30-table normalized schema, and standalone Python intelligence engines.' },
          { t: 'Zero Mandatory Cloud Lock-In', d: 'Runs 100% locally with SQLite & Scikit-learn. Plug in PostgreSQL/Supabase, Gemini/Groq, or AWS S3 adapters seamlessly when ready.' },
          { t: 'Honest AI Guardrails', d: 'Separates sensor anomalies, fault probabilities, Bayesian hypotheses, forecasts, and recommendations — abstaining when data trust is low.' },
        ].map((c) => (
          <div key={c.t} className="pq-card p-6">
            <h3 className="font-semibold text-white">{c.t}</h3>
            <p className="mt-2 text-xs leading-relaxed text-[#9AAAC0]">{c.d}</p>
          </div>
        ))}
      </div>
      <div className="mt-8 flex gap-3">
        <Link to="/register" className="pq-btn-primary">Create Organization</Link>
        <Link to="/engines" className="pq-btn-secondary">Explore Intelligence Engines</Link>
      </div>
    </MarketingShell>
  );
}

export function FeaturesPage() {
  const feats = [
    { i: Database, t: '16-Step Data Intelligence Wizard', d: 'CSV, XLSX, JSON ingestion with auto column mapping, unit conversion, outlier flags, and downloadable validation CSV reports.' },
    { i: Activity, t: 'Sensor Trust Scoring', d: 'Detects missingness, flatlining, spikes, physical violations, and monotonic drift before trusting an ML inference.' },
    { i: GitBranch, t: 'Bayesian Causal & Propagation Graphs', d: 'Compares competing causes alongside NetworkX component dependency blast radius visualization.' },
    { i: TrendingUp, t: 'Uncertainty-Aware Forecasting', d: 'OLS trend projection with 90% prediction intervals and a strict honesty gate blocking unvalidated RUL numbers.' },
    { i: Sliders, t: '3D Digital Twin & What-If Lab', d: 'Interactive Three.js AHU model with 2D schematic fallback and 5-option counterfactual cost/downtime comparisons.' },
    { i: ShieldCheck, t: 'Continuous Learning Governance', d: 'Verified technician outcomes create versioned learning datasets for offline training requiring explicit human promotion.' },
  ];
  return (
    <MarketingShell eyebrow="Capabilities" title="Full-Lifecycle Features" subtitle="Built as a complete end-to-end engineering product, from raw CSV upload to audit-ready PDF reporting.">
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {feats.map((f) => {
          const Icon = f.i;
          return (
            <div key={f.t} className="pq-card-hover p-5">
              <Icon className="mb-3 h-6 w-6 text-[#00D5FF]" />
              <h3 className="text-sm font-semibold text-white">{f.t}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[#9AAAC0]">{f.d}</p>
            </div>
          );
        })}
      </div>
    </MarketingShell>
  );
}

export function EnginesPage() {
  const engines = [
    { name: '1. Sensor Trust & Validation Engine', tech: 'Pandas • NumPy • MAD • Domain Bounds', detail: 'Weights completeness (25%), validity (25%), consistency (20%), timeliness (15%), and sensor reliability (15%).' },
    { name: '2. Anomaly Detection & Novelty Gate', tech: 'Isolation Forest • Z-score • IQR • Rolling Stats', detail: 'Flags unusual rows and isolates contradictory patterns into unknown/unclassified anomalies.' },
    { name: '3. Fault Classification & SHAP', tech: 'Random Forest • XGBoost • SHAP TreeExplainer', detail: 'Outputs class probabilities, entropy uncertainty, and local feature attributions with explicit non-causal disclaimers.' },
    { name: '4. Bayesian Causal & Propagation', tech: 'Bayesian Likelihood Ratios • NetworkX DAG', detail: 'Evaluates competing hypotheses with supporting/contradicting/missing evidence and Adaptive Sensor recommendations.' },
    { name: '5. Digital Twin & Counterfactuals', tech: 'Three.js • Affinity Laws • ε-NTU Proxy', detail: 'Simulates filter ΔP, coil fouling, valve lag, airflow, energy cost, and CO₂ deltas transparently.' },
    { name: '6. Maintenance Schedule Optimizer', tech: 'Google OR-Tools CP-SAT', detail: 'Assigns prioritized inspections across technician capacity and skill constraints with mandatory human approval.' },
  ];
  return (
    <MarketingShell eyebrow="Six Intelligence Engines" title="Purpose-Built Analytical Stack" subtitle="Every mathematical output comes from verifiable numerical models — LLMs are restricted strictly to natural-language explanation.">
      <div className="space-y-4">
        {engines.map((e) => (
          <div key={e.name} className="pq-card flex flex-col justify-between gap-3 p-5 sm:flex-row sm:items-center">
            <div>
              <h3 className="text-base font-semibold text-white">{e.name}</h3>
              <p className="mt-1 text-xs text-[#9AAAC0]">{e.detail}</p>
            </div>
            <span className="shrink-0 rounded-full border border-[#00E0B8]/30 bg-[#00E0B8]/10 px-3 py-1 font-mono text-[11px] text-[#00E0B8]">{e.tech}</span>
          </div>
        ))}
      </div>
    </MarketingShell>
  );
}

export function HowItWorksPage() {
  const steps = [
    ['01', 'Register Organization & Assets', 'Create a tenant-isolated workspace and register AHUs, fans, coils, valves, and sensors with criticality and specs.'],
    ['02', 'Upload & Validate Sensor Telemetry', 'Ingest CSV, XLSX, or JSON files through the 16-step mapping, unit-normalization, and data-trust pipeline.'],
    ['03', 'Investigate Anomalies & Hypotheses', 'Execute multi-method detection, SHAP explanations, Bayesian causal reasoning, and propagation analysis.'],
    ['04', 'Simulate & Compare Preventive Options', 'Test degradation scenarios in the 3D/2D Digital Twin and evaluate options A–E in the What-If Lab.'],
    ['05', 'Optimize, Approve & Execute', 'Schedule inspections via OR-Tools, approve recommendations as a manager, and log actual technician findings.'],
    ['06', 'Report, Audit & Controlled Learning', 'Export PDF/CSV/XLSX reports, inspect immutable audit logs, and promote candidate models only after human review.'],
  ];
  return (
    <MarketingShell eyebrow="Methodology" title="How PREVENTIQ AI Works" subtitle="A closed-loop, human-in-the-loop reliability workflow connecting raw industrial telemetry to verified preventive outcomes.">
      <div className="grid gap-4 md:grid-cols-2">
        {steps.map(([num, title, desc]) => (
          <div key={num} className="pq-card p-5 flex gap-4">
            <span className="font-mono text-xl font-bold text-[#00D5FF]">{num}</span>
            <div>
              <h3 className="text-sm font-semibold text-white">{title}</h3>
              <p className="mt-1 text-xs leading-relaxed text-[#9AAAC0]">{desc}</p>
            </div>
          </div>
        ))}
      </div>
    </MarketingShell>
  );
}

export function IndustriesPage() {
  return (
    <MarketingShell eyebrow="Industry Applications" title="Commercial HVAC First. Extensible by Architecture." subtitle="Initial deep domain models target commercial building Air Handling Units (AHUs), designed cleanly for future industrial asset adapters.">
      <div className="grid gap-5 md:grid-cols-3">
        {[
          { icon: Building2, title: 'Commercial Offices & Campuses (Active)', desc: 'AHUs, cooling coils, supply fans, control valves, filter banks, and zone comfort sensors.' },
          { icon: Cpu, title: 'Laboratories & Hospitals (Active)', desc: 'Critical ventilation monitoring where airflow stability and sensor trust are paramount.' },
          { icon: Factory, title: 'Future Industrial Adapters (Extensible)', desc: 'Architecture supports chillers, pumps, compressors, and multimodal vibration/thermal inputs later.' },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.title} className="pq-card p-6">
              <Icon className="mb-3 h-7 w-7 text-[#00E0B8]" />
              <h3 className="text-sm font-semibold text-white">{item.title}</h3>
              <p className="mt-2 text-xs leading-relaxed text-[#9AAAC0]">{item.desc}</p>
            </div>
          );
        })}
      </div>
    </MarketingShell>
  );
}

export function SecurityPage() {
  return (
    <MarketingShell eyebrow="Security & Governance" title="Security, Privacy & Human Oversight" subtitle="Enforced server-side across every API endpoint and database policy — never relying on hidden buttons alone.">
      <div className="grid gap-4 sm:grid-cols-2">
        {[
          '7-role server-enforced RBAC (Super Admin, Org Admin, Maintenance Manager, Engineer, Technician, Analyst, Viewer)',
          'Organization-level isolation across all 30 normalized tables & Supabase Row Level Security DDL',
          'bcrypt password hashing, signed JWT tokens, HttpOnly cookie option, CORS allowlist & rate limiting',
          'Validated file extensions (.csv/.xlsx/.json), 20 MB upload ceiling & sanitized storage filenames',
          'Append-only immutable audit logs (trigger-protected in PostgreSQL) capturing every state change',
          'Zero secret API keys in frontend bundles; zero autonomous equipment shutdown or BMS writes',
        ].map((text) => (
          <div key={text} className="pq-card flex items-start gap-3 p-4">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#23C98A]" />
            <span className="text-xs leading-relaxed text-[#C7D3E3]">{text}</span>
          </div>
        ))}
      </div>
      <div className="mt-6 flex items-center gap-2 rounded-lg border border-[#00D5FF]/25 bg-[#00D5FF]/5 p-4 text-xs text-[#9AAAC0]">
        <Lock className="h-4 w-4 shrink-0 text-[#00D5FF]" />
        Review the complete SQL Row Level Security policies in <code className="font-mono text-[#00D5FF]">database/schema.sql</code> and architecture notes in <code className="font-mono text-[#00D5FF]">docs/</code>.
      </div>
    </MarketingShell>
  );
}

export function ContactPage() {
  const pushToast = useUIStore((s) => s.pushToast);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [msg, setMsg] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !email.includes('@') || msg.trim().length < 10) {
      pushToast({ type: 'warning', title: 'Incomplete form', message: 'Please enter a valid name, email, and message (10+ characters).' });
      return;
    }
    setSubmitted(true);
    pushToast({ type: 'success', title: 'Inquiry recorded', message: 'Prototype contact form validated locally (no external email relay configured).' });
  };

  return (
    <MarketingShell eyebrow="Contact" title="Get in Touch" subtitle="Questions about deploying PREVENTIQ AI with your building management system, LBNL datasets, or Supabase/AWS infrastructure?">
      <div className="grid gap-8 md:grid-cols-2">
        <div className="pq-card p-6">
          {submitted ? (
            <div className="py-8 text-center">
              <CheckCircle2 className="mx-auto mb-3 h-10 w-10 text-[#23C98A]" />
              <h3 className="text-lg font-semibold text-white">Message Recorded Locally</h3>
              <p className="mt-2 text-xs text-[#9AAAC0]">Email dispatch is disabled in local prototype mode. Configure SMTP/email provider to deliver outbound inquiries.</p>
              <button onClick={() => { setSubmitted(false); setName(''); setEmail(''); setMsg(''); }} className="pq-btn-secondary mt-5 text-xs">Send Another</button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs text-[#9AAAC0]">Full Name</label>
                <input value={name} onChange={(e) => setName(e.target.value)} className="pq-input" placeholder="Alex Rivera" />
              </div>
              <div>
                <label className="mb-1 block text-xs text-[#9AAAC0]">Work Email</label>
                <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" className="pq-input" placeholder="alex@company.com" />
              </div>
              <div>
                <label className="mb-1 block text-xs text-[#9AAAC0]">Message</label>
                <textarea value={msg} onChange={(e) => setMsg(e.target.value)} rows={4} className="pq-input" placeholder="Tell us about your HVAC assets or integration goals..." />
              </div>
              <button type="submit" className="pq-btn-primary w-full"><Send className="h-4 w-4" /> Submit Inquiry</button>
            </form>
          )}
        </div>
        <div className="space-y-4">
          <div className="pq-card p-5">
            <Mail className="mb-2 h-5 w-5 text-[#00D5FF]" />
            <div className="text-sm font-semibold text-white">Engineering &amp; Research</div>
            <p className="mt-1 text-xs text-[#9AAAC0]">See <code className="font-mono text-[#00D5FF]">docs/setup.md</code> for local setup, Supabase migration, and API documentation at <code className="font-mono">/api/docs</code>.</p>
          </div>
          <div className="pq-card p-5">
            <ShieldCheck className="mb-2 h-5 w-5 text-[#00E0B8]" />
            <div className="text-sm font-semibold text-white">Try the Live Platform Right Now</div>
            <p className="mt-1 text-xs text-[#9AAAC0]">Launch the isolated synthetic demonstration facility from the Sign In page without waiting for external provisioning.</p>
            <Link to="/login" className="pq-btn-secondary mt-3 text-xs">Go to Sign In</Link>
          </div>
        </div>
      </div>
    </MarketingShell>
  );
}
