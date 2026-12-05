import React, { useState } from 'react';
import {
  Activity,
  BarChart3,
  Briefcase,
  Calculator,
  CalendarClock,
  FileSpreadsheet,
  Gauge,
  History,
  LayoutDashboard,
  LineChart,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  TrendingUp,
  X,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { clsx } from 'clsx';
import type { AuthUser } from '../types/bond';
import type { DisplayCurrency } from '../utils/format';

const NAV_ITEMS: { to: string; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { to: '/overview', label: 'Overview', icon: LayoutDashboard },
  { to: '/pricing', label: 'Bond Pricing', icon: Calculator },
  { to: '/explorer', label: 'Bond Explorer', icon: Search },
  { to: '/portfolio', label: 'Portfolio Analytics', icon: Briefcase },
  { to: '/cashflows', label: 'Cash Flow Analysis', icon: CalendarClock },
  { to: '/yield-curve', label: 'Yield Curve', icon: LineChart },
  { to: '/risk', label: 'Risk Analytics', icon: Activity },
  { to: '/market-simulation', label: 'Market Simulation', icon: SlidersHorizontal },
  { to: '/demand-elasticity', label: 'Demand Elasticity', icon: TrendingUp },
  { to: '/bulk-pricing', label: 'Bulk Pricing', icon: FileSpreadsheet },
  { to: '/benchmarks', label: 'Performance Benchmarks', icon: Gauge },
  { to: '/history', label: 'Calculation History', icon: History },
  { to: '/settings', label: 'Settings & Access', icon: Settings },
];

export function DashboardLayout({
  darkMode,
  onToggleTheme,
  displayCurrency,
  onChangeCurrency,
  backendStatus,
  currentUser,
  onLogout,
  children,
}: {
  darkMode: boolean;
  onToggleTheme: () => void;
  displayCurrency: DisplayCurrency;
  onChangeCurrency: (ccy: DisplayCurrency) => void;
  backendStatus: 'connected' | 'checking' | 'offline';
  currentUser: AuthUser;
  onLogout: () => void;
  children: React.ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const roleBadgeClass =
    currentUser.role === 'ADMIN'
      ? 'border-teal-400/30 bg-teal-500/15 text-teal-300'
      : currentUser.role === 'QUANT_ANALYST'
        ? 'border-blue-400/30 bg-blue-500/15 text-blue-300'
        : 'border-amber-400/30 bg-amber-500/15 text-amber-300';

  const sidebarContent = (
    <div className="flex h-full flex-col border-r border-slate-200 bg-white dark:border-white/[0.08] dark:bg-[#070B14]/85 dark:backdrop-blur-xl">
      <div className="flex h-14 items-center justify-between border-b border-slate-200 px-4 dark:border-white/[0.08]">
        <div className="flex items-center gap-2.5 text-left">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-teal-400 to-blue-600 font-mono text-sm font-bold text-white shadow-[0_0_18px_rgba(45,212,191,0.3)]">
            BX
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white">
              BondX Engine
            </div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              Fixed-Income Workbench
            </div>
          </div>
        </div>
        <button
          onClick={() => setMobileOpen(false)}
          className="rounded p-1 text-slate-400 hover:text-slate-200 lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                clsx(
                  'flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-gradient-to-r from-teal-500/15 to-blue-600/15 text-teal-600 dark:border dark:border-teal-400/20 dark:text-teal-300'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-white/[0.05] dark:hover:text-slate-100',
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="border-t border-slate-200 p-3 text-xs dark:border-white/[0.08]">
        <div className="mb-2.5 rounded-lg border border-slate-200 bg-slate-50 p-2.5 dark:border-white/10 dark:bg-white/[0.03]">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate font-medium text-slate-800 dark:text-white">
              {currentUser.full_name}
            </span>
            <span className={clsx('rounded border px-1.5 py-0.5 text-[10px] font-semibold', roleBadgeClass)}>
              {currentUser.role}
            </span>
          </div>
          <div className="mt-0.5 truncate text-[11px] text-slate-500">{currentUser.email}</div>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-slate-500 dark:text-slate-400">Engine API</span>
          <span
            className={clsx(
              'inline-flex items-center gap-1.5 font-medium',
              backendStatus === 'connected'
                ? 'text-emerald-600 dark:text-teal-400'
                : backendStatus === 'checking'
                  ? 'text-amber-500'
                  : 'text-rose-500',
            )}
          >
            <span
              className={clsx(
                'h-2 w-2 rounded-full',
                backendStatus === 'connected'
                  ? 'bg-teal-400'
                  : backendStatus === 'checking'
                    ? 'bg-amber-500'
                    : 'bg-rose-500',
              )}
            />
            {backendStatus === 'connected'
              ? 'Healthy'
              : backendStatus === 'checking'
                ? 'Connecting'
                : 'Offline'}
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <div
      className={clsx(
        'relative flex min-h-screen',
        darkMode ? 'bondx-workbench-bg text-slate-100' : 'bg-slate-50 text-slate-900',
      )}
    >
      {darkMode && (
        <div
          aria-hidden="true"
          className="pointer-events-none fixed inset-0 z-0 grid grid-cols-10 opacity-25 sm:grid-cols-[repeat(16,minmax(0,1fr))] md:grid-cols-[repeat(20,minmax(0,1fr))]"
        >
          {Array.from({ length: 20 }).map((_, idx) => (
            <div key={idx} className="bondx-fluted-column h-full w-full" />
          ))}
        </div>
      )}

      <aside className="relative z-10 hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64">{sidebarContent}</div>
          <div className="flex-1 bg-black/70" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 dark:border-white/[0.08] dark:bg-[#070B14]/75 dark:backdrop-blur-xl">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-white/10 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <BarChart3 className="h-4 w-4 text-teal-400" />
              <span className="font-medium text-slate-700 dark:text-slate-100">
                Institutional Fixed-Income Pricing & Analytics
              </span>
              <span className="hidden rounded border border-teal-400/30 bg-teal-500/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-teal-600 dark:text-teal-300 sm:inline">
                Synthetic Demo Data
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <div className="inline-flex items-center rounded-md border border-slate-200 bg-slate-100 p-0.5 text-xs font-medium dark:border-white/15 dark:bg-white/[0.04]">
              {(['USD', 'INR'] as const).map((ccy) => (
                <button
                  key={ccy}
                  type="button"
                  onClick={() => onChangeCurrency(ccy)}
                  className={clsx(
                    'rounded px-2 py-1 transition-colors',
                    displayCurrency === ccy
                      ? 'bg-gradient-to-r from-teal-500 to-blue-600 text-white shadow-sm'
                      : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white',
                  )}
                >
                  {ccy === 'INR' ? '₹ INR' : '$ USD'}
                </button>
              ))}
            </div>
            <button
              onClick={onToggleTheme}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-white/15 dark:bg-white/[0.04] dark:text-slate-200 dark:hover:bg-white/10"
            >
              {darkMode ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">{darkMode ? 'Light' : 'Dark'}</span>
            </button>
            <button
              onClick={onLogout}
              className="inline-flex items-center gap-1.5 rounded-md border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-500/20 dark:text-rose-300"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            {currentUser.role === 'VIEWER' && (
              <div className="mb-4 flex items-center gap-2 rounded-lg border border-amber-400/25 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200">
                <ShieldCheck className="h-4 w-4 shrink-0 text-amber-400" />
                <span>
                  Signed in with <strong>VIEWER</strong> authorization (read-only access to Bond Explorer, Cash Flows, Yield Curves, Overview, and History). Sign in as Quant Analyst or Admin to execute mutations.
                </span>
              </div>
            )}
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
