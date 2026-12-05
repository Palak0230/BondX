import React from 'react';
import { AlertTriangle, CheckCircle2, Info } from 'lucide-react';
import { clsx } from 'clsx';

export function Card({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={clsx(
        'rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-white/[0.1] dark:bg-[#0B1221]/80 dark:shadow-[0_12px_40px_rgba(0,0,0,0.45)] dark:backdrop-blur-xl',
        className,
      )}
    >
      {children}
    </div>
  );
}

export function SectionHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
          {title}
        </h1>
        {subtitle && (
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{subtitle}</p>
        )}
      </div>
      {action && <div className="flex items-center gap-2">{action}</div>}
    </div>
  );
}

export function StatCard({
  label,
  value,
  subvalue,
  tone = 'default',
}: {
  label: string;
  value: string;
  subvalue?: string;
  tone?: 'default' | 'emerald' | 'amber' | 'sky';
}) {
  const accent =
    tone === 'emerald'
      ? 'text-emerald-600 dark:text-emerald-400'
      : tone === 'amber'
        ? 'text-amber-600 dark:text-amber-400'
        : tone === 'sky'
          ? 'text-sky-600 dark:text-sky-400'
          : 'text-slate-900 dark:text-slate-100';

  return (
    <Card className="p-4">
      <div className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
        {label}
      </div>
      <div className={clsx('mt-1.5 font-mono text-2xl font-semibold tabular-nums', accent)}>
        {value}
      </div>
      {subvalue && (
        <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subvalue}</div>
      )}
    </Card>
  );
}

export function Badge({
  children,
  variant = 'neutral',
}: {
  children: React.ReactNode;
  variant?: 'neutral' | 'success' | 'warning' | 'danger' | 'info';
}) {
  const styles = {
    neutral: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
    success: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
    warning: 'bg-amber-500/15 text-amber-700 dark:text-amber-300',
    danger: 'bg-rose-500/15 text-rose-700 dark:text-rose-300',
    info: 'bg-sky-500/15 text-sky-700 dark:text-sky-300',
  };
  return (
    <span
      className={clsx(
        'inline-flex items-center rounded px-2 py-0.5 text-xs font-medium',
        styles[variant],
      )}
    >
      {children}
    </span>
  );
}

export function NoticeBanner({
  tone = 'info',
  title,
  children,
}: {
  tone?: 'info' | 'warning' | 'success';
  title: string;
  children: React.ReactNode;
}) {
  const Icon = tone === 'warning' ? AlertTriangle : tone === 'success' ? CheckCircle2 : Info;
  const styles = {
    info: 'border-sky-500/30 bg-sky-500/5 text-sky-800 dark:border-teal-400/25 dark:bg-teal-500/10 dark:text-teal-100',
    warning: 'border-amber-500/30 bg-amber-500/5 text-amber-800 dark:border-amber-400/30 dark:bg-amber-500/10 dark:text-amber-200',
    success: 'border-emerald-500/30 bg-emerald-500/5 text-emerald-800 dark:border-emerald-400/30 dark:bg-emerald-500/10 dark:text-emerald-200',
  };
  return (
    <div className={clsx('flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs', styles[tone])}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        <span className="font-semibold">{title}: </span>
        <span>{children}</span>
      </div>
    </div>
  );
}

export function Button({
  children,
  variant = 'primary',
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'danger';
}) {
  const styles = {
    primary: 'bg-gradient-to-r from-teal-500 to-blue-600 text-white hover:from-teal-400 hover:to-blue-500 disabled:opacity-50 shadow-sm',
    secondary:
      'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 dark:border-white/15 dark:bg-white/[0.04] dark:text-slate-200 dark:hover:bg-white/[0.09] disabled:opacity-50',
    danger: 'bg-rose-600 text-white hover:bg-rose-500 disabled:opacity-50',
  };
  return (
    <button
      {...props}
      className={clsx(
        'inline-flex items-center justify-center gap-1.5 rounded-md px-3.5 py-2 text-sm font-medium transition-colors',
        styles[variant],
        className,
      )}
    >
      {children}
    </button>
  );
}

export const inputClassName =
  'w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 focus:border-teal-400 focus:outline-none dark:border-white/15 dark:bg-[#060910]/90 dark:text-slate-100';
