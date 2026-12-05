import React, { useEffect, useState } from 'react';
import { Lock, ShieldCheck, UserPlus, X } from 'lucide-react';
import { bondxApi } from '../services/api';
import type { AuthTokenResponse } from '../types/bond';

const DEMO_ACCOUNTS = [
  { label: 'Admin', email: 'admin@bondx.io', pass: 'Admin@BondX2026', desc: 'Full CRUD, Benchmarks & User Roles' },
  { label: 'Quant Analyst', email: 'quant@bondx.io', pass: 'Quant@BondX2026', desc: 'Pricing, Risk, Simulations & CSV' },
  { label: 'Viewer', email: 'viewer@bondx.io', pass: 'Viewer@BondX2026', desc: 'Read-Only Portfolio & Explorer' },
];

const DEMO_EMAILS = new Set(DEMO_ACCOUNTS.map((a) => a.email));

export function AuthModal({
  open,
  initialMode = 'login',
  onClose,
  onSuccess,
}: {
  open: boolean;
  initialMode?: 'login' | 'register';
  onClose: () => void;
  onSuccess: (auth: AuthTokenResponse) => void;
}) {
  const [mode, setMode] = useState<'login' | 'register'>(initialMode);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [requestedRole, setRequestedRole] = useState<'QUANT_ANALYST' | 'VIEWER'>('QUANT_ANALYST');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setMode(initialMode);
      setError(null);
      if (initialMode === 'register' && DEMO_EMAILS.has(email)) {
        setEmail('');
        setPassword('');
      }
    }
  }, [open, initialMode]);

  if (!open) return null;

  const switchMode = (nextMode: 'login' | 'register') => {
    setMode(nextMode);
    setError(null);
    if (nextMode === 'register' && DEMO_EMAILS.has(email)) {
      setEmail('');
      setPassword('');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const cleanEmail = email.trim();
      const res =
        mode === 'login'
          ? await bondxApi.login(cleanEmail, password)
          : await bondxApi.register({
              email: cleanEmail,
              full_name: fullName.trim(),
              password,
              requested_role: requestedRole,
            });
      onSuccess(res);
    } catch (err) {
      setError((err as Error).message || 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  };

  const quickLogin = async (demoEmail: string, demoPass: string) => {
    setMode('login');
    setEmail(demoEmail);
    setPassword(demoPass);
    setError(null);
    setLoading(true);
    try {
      const res = await bondxApi.login(demoEmail, demoPass);
      onSuccess(res);
    } catch (err) {
      setError((err as Error).message || 'Sign-in failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-md">
      <div className="relative w-full max-w-md overflow-hidden rounded-2xl border border-white/15 bg-[#080E1E]/95 p-6 text-slate-100 shadow-[0_24px_80px_rgba(37,99,235,0.35)]">
        <div className="pointer-events-none absolute -top-24 left-1/2 h-48 w-72 -translate-x-1/2 rounded-full bg-teal-400/15 blur-3xl" />

        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-full p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
          aria-label="Close authentication modal"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="mb-5 flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-teal-400/30 bg-teal-400/10 text-teal-300">
            {mode === 'login' ? <Lock className="h-4 w-4" /> : <UserPlus className="h-4 w-4" />}
          </div>
          <div>
            <h2 className="text-base font-semibold text-white">
              {mode === 'login' ? 'Sign in to BondX Workbench' : 'Register for BondX'}
            </h2>
            <p className="text-xs text-slate-400">
              Role-based access control (JWT HS256)
            </p>
          </div>
        </div>

        <div className="mb-4 grid grid-cols-2 rounded-full border border-white/10 bg-white/[0.04] p-1 text-xs">
          <button
            type="button"
            onClick={() => switchMode('login')}
            className={`rounded-full py-1.5 font-medium transition ${
              mode === 'login' ? 'bg-white text-slate-950' : 'text-slate-400 hover:text-white'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => switchMode('register')}
            className={`rounded-full py-1.5 font-medium transition ${
              mode === 'register' ? 'bg-white text-slate-950' : 'text-slate-400 hover:text-white'
            }`}
          >
            Register Now
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          {mode === 'register' && (
            <div>
              <label className="mb-1 block text-slate-300">Full Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Aarav Sharma"
                className="w-full rounded-lg border border-white/15 bg-white/[0.04] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-teal-400 focus:outline-none"
              />
            </div>
          )}

          <div>
            <label className="mb-1 block text-slate-300">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={mode === 'register' ? 'you@company.in' : 'quant@bondx.io'}
              className="w-full rounded-lg border border-white/15 bg-white/[0.04] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-teal-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-slate-300">
              Password {mode === 'register' && <span className="text-slate-500">(min. 8 characters)</span>}
            </label>
            <input
              type="password"
              required
              minLength={mode === 'register' ? 8 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === 'register' ? 'Create a strong password' : 'Enter your password'}
              className="w-full rounded-lg border border-white/15 bg-white/[0.04] px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-teal-400 focus:outline-none"
            />
          </div>

          {mode === 'register' && (
            <div>
              <label className="mb-1 block text-slate-300">Workspace Role</label>
              <select
                value={requestedRole}
                onChange={(e) => setRequestedRole(e.target.value as 'QUANT_ANALYST' | 'VIEWER')}
                className="w-full rounded-lg border border-white/15 bg-[#0A1328] px-3 py-2 text-sm text-white focus:border-teal-400 focus:outline-none"
              >
                <option value="QUANT_ANALYST">Quant Analyst (Pricing, Risk, Simulations, CSV)</option>
                <option value="VIEWER">Viewer (Read-Only Explorer & Audit)</option>
              </select>
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="mt-1 flex w-full items-center justify-center gap-2 rounded-full bg-white py-2.5 text-sm font-medium text-slate-950 transition hover:bg-slate-100 disabled:opacity-50"
          >
            {loading
              ? 'Authenticating...'
              : mode === 'login'
                ? 'Sign In & Open Workbench'
                : 'Register Now & Enter Workbench'}
          </button>

          <div className="pt-1 text-center text-[11px] text-slate-400">
            {mode === 'login' ? (
              <>
                New to BondX?{' '}
                <button
                  type="button"
                  onClick={() => switchMode('register')}
                  className="font-medium text-teal-300 underline underline-offset-4 hover:text-teal-200"
                >
                  Register now
                </button>
              </>
            ) : (
              <>
                Already have an account?{' '}
                <button
                  type="button"
                  onClick={() => switchMode('login')}
                  className="font-medium text-teal-300 underline underline-offset-4 hover:text-teal-200"
                >
                  Sign in
                </button>
              </>
            )}
          </div>
        </form>

        <div className="mt-4 border-t border-white/10 pt-4">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-medium text-slate-400">
            <ShieldCheck className="h-3.5 w-3.5 text-teal-400" />
            <span>One-Click Demo Credentials (Verify RBAC Tiers)</span>
          </div>
          <div className="grid grid-cols-3 gap-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.label}
                type="button"
                disabled={loading}
                onClick={() => quickLogin(acc.email, acc.pass)}
                title={acc.desc}
                className="rounded-lg border border-white/10 bg-white/[0.03] px-2 py-2 text-center transition hover:border-teal-400/40 hover:bg-teal-400/10"
              >
                <div className="text-[11px] font-semibold text-white">{acc.label}</div>
                <div className="mt-0.5 truncate text-[10px] text-slate-400">{acc.email.split('@')[0]}</div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
