import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { ArrowRight, Loader2, ShieldCheck, Sparkles } from 'lucide-react';
import { BrandLogo } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useAuthStore } from '../../stores/authStore';
import { useUIStore } from '../../stores/uiStore';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

const registerSchema = z.object({
  full_name: z.string().min(2, 'Enter your full name'),
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  organization_name: z.string().min(2, 'Organization name is required'),
  industry: z.string().min(2),
  load_demo_workspace: z.boolean().default(true),
});

export function LoginPage() {
  const navigate = useNavigate();
  const setAuth = useAuthStore((s) => s.setAuth);
  const pushToast = useUIStore((s) => s.pushToast);
  const [demoLoading, setDemoLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<z.infer<typeof loginSchema>>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (vals: z.infer<typeof loginSchema>) => {
    setErr(null);
    try {
      const res = await apiRequest('/auth/login', { method: 'POST', body: JSON.stringify(vals) });
      setAuth(res.access_token, res.user);
      pushToast({ type: 'success', title: 'Welcome back', message: `Signed in to ${res.user.organization_name}` });
      navigate('/app');
    } catch (e: any) {
      setErr(e.message || 'Sign in failed.');
    }
  };

  const handleDemo = async () => {
    setDemoLoading(true);
    setErr(null);
    try {
      const res = await apiRequest('/auth/demo-login', { method: 'POST' });
      setAuth(res.access_token, res.user);
      pushToast({ type: 'info', title: 'Demonstration Mode Active', message: 'Loaded synthetic HVAC facility (NOT real measurements).' });
      navigate('/app');
    } catch (e: any) {
      setErr(e.message || 'Unable to start demo workspace.');
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-4rem)] items-center justify-center px-4 py-12">
      <div className="pq-glass w-full max-w-md border-[#27354A] p-7 shadow-card animate-fade-in">
        <div className="mb-6 text-center">
          <div className="inline-flex justify-center"><BrandLogo /></div>
          <h1 className="mt-4 text-2xl font-bold text-white">Sign In</h1>
          <p className="mt-1 text-xs text-[#9AAAC0]">Access your PREVENTIQ AI Reliability Command Center.</p>
        </div>

        <button onClick={handleDemo} disabled={demoLoading} className="pq-btn-primary mb-5 w-full py-2.5">
          {demoLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          Load Demonstration Workspace
        </button>

        <div className="relative mb-5 text-center">
          <div className="absolute inset-0 flex items-center"><div className="w-full border-t border-[#27354A]" /></div>
          <span className="relative bg-[#101827] px-3 text-[10px] uppercase tracking-widest text-[#9AAAC0]">or sign in with account</span>
        </div>

        {err && <div className="mb-4 rounded-lg border border-[#FF5268]/40 bg-[#FF5268]/10 px-3 py-2 text-xs text-[#FF99A7]">{err}</div>}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Email</label>
            <input {...register('email')} type="email" className="pq-input" placeholder="engineer@organization.com" />
            {errors.email && <p className="mt-1 text-[11px] text-[#FF7A8B]">{errors.email.message}</p>}
          </div>
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Password</label>
            <input {...register('password')} type="password" className="pq-input" placeholder="••••••••" />
            {errors.password && <p className="mt-1 text-[11px] text-[#FF7A8B]">{errors.password.message}</p>}
          </div>
          <button type="submit" disabled={isSubmitting} className="pq-btn-secondary w-full py-2.5">
            {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <>Sign In <ArrowRight className="h-4 w-4" /></>}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-[#9AAAC0]">
          Don&apos;t have an organization yet? <Link to="/register" className="font-medium text-[#00D5FF] hover:underline">Create Account</Link>
        </p>
      </div>
    </div>
  );
}

export function RegisterPage() {
  const navigate = useNavigate();
  const setAuth = useAuthStore((s) => s.setAuth);
  const pushToast = useUIStore((s) => s.pushToast);
  const [err, setErr] = useState<string | null>(null);

  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(registerSchema),
    defaultValues: { industry: 'Commercial HVAC & Facilities', load_demo_workspace: true },
  });

  const onSubmit = async (vals: z.infer<typeof registerSchema>) => {
    setErr(null);
    try {
      const res = await apiRequest('/auth/register', { method: 'POST', body: JSON.stringify(vals) });
      setAuth(res.access_token, res.user);
      pushToast({ type: 'success', title: 'Workspace created', message: `Welcome to ${res.user.organization_name}` });
      navigate('/app');
    } catch (e: any) {
      setErr(e.message || 'Registration failed.');
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-4rem)] items-center justify-center px-4 py-12">
      <div className="pq-glass w-full max-w-lg border-[#27354A] p-7 shadow-card animate-fade-in">
        <div className="mb-5 text-center">
          <div className="inline-flex justify-center"><BrandLogo /></div>
          <h1 className="mt-3 text-2xl font-bold text-white">Create Account &amp; Organization</h1>
          <p className="mt-1 text-xs text-[#9AAAC0]">Provision an isolated workspace for your assets and sensor telemetry.</p>
        </div>

        {err && <div className="mb-4 rounded-lg border border-[#FF5268]/40 bg-[#FF5268]/10 px-3 py-2 text-xs text-[#FF99A7]">{err}</div>}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-3.5">
          <div className="grid gap-3.5 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Full Name</label>
              <input {...register('full_name')} className="pq-input" placeholder="Priya Nair" />
              {errors.full_name && <p className="mt-1 text-[11px] text-[#FF7A8B]">{errors.full_name.message}</p>}
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Organization Name</label>
              <input {...register('organization_name')} className="pq-input" placeholder="Meridian Facilities" />
              {errors.organization_name && <p className="mt-1 text-[11px] text-[#FF7A8B]">{errors.organization_name.message}</p>}
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-[#9AAAC0]">Work Email</label>
            <input {...register('email')} type="email" className="pq-input" placeholder="priya@meridian.com" />
            {errors.email && <p className="mt-1 text-[11px] text-[#FF7A8B]">{errors.email.message}</p>}
          </div>
          <div className="grid gap-3.5 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Password (8+ chars)</label>
              <input {...register('password')} type="password" className="pq-input" placeholder="••••••••" />
              {errors.password && <p className="mt-1 text-[11px] text-[#FF7A8B]">{errors.password.message}</p>}
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#9AAAC0]">Industry</label>
              <input {...register('industry')} className="pq-input" />
            </div>
          </div>
          <label className="flex items-start gap-2.5 rounded-lg border border-[#27354A] bg-[#0B1220] p-3 text-xs text-[#9AAAC0] cursor-pointer">
            <input type="checkbox" {...register('load_demo_workspace')} className="mt-0.5 accent-[#00D5FF]" />
            <span>
              <strong className="text-white">Pre-load clearly labeled demonstration HVAC assets</strong> (AHU-001 to VALVE-001 synthetic datasets so you can inspect the platform right away).
            </span>
          </label>
          <button type="submit" disabled={isSubmitting} className="pq-btn-primary w-full py-2.5">
            {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <>Provision Workspace <ArrowRight className="h-4 w-4" /></>}
          </button>
        </form>

        <div className="mt-4 flex items-center justify-center gap-1.5 text-[11px] text-[#9AAAC0]">
          <ShieldCheck className="h-3.5 w-3.5 text-[#23C98A]" /> Passwords hashed with bcrypt • Org-level isolation enforced
        </div>
        <p className="mt-3 text-center text-xs text-[#9AAAC0]">
          Already registered? <Link to="/login" className="font-medium text-[#00D5FF] hover:underline">Sign In</Link>
        </p>
      </div>
    </div>
  );
}
