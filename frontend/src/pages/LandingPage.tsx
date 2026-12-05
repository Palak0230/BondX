import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, ArrowRight, MoreVertical, Plus, Shield, Sparkles } from 'lucide-react';
import { bondxApi } from '../services/api';
import { convertCurrencyAmount, fmtCurrency, type DisplayCurrency } from '../utils/format';
import type { AuthUser } from '../types/bond';

const FLUTED_COLUMNS = Array.from({ length: 20 });

const NAV_TABS = [
  {
    id: 'Home',
    label: 'Home',
    summary: 'Deterministic DCF engine across 6 day-count conventions, irregular stubs & Brent YTM solver.',
  },
] as const;

export function LandingPage({
  currentUser,
  displayCurrency,
  onChangeCurrency,
  onOpenAuth,
  onEnterWorkbench,
}: {
  currentUser: AuthUser | null;
  displayCurrency: DisplayCurrency;
  onChangeCurrency: (ccy: DisplayCurrency) => void;
  onOpenAuth: (mode: 'login' | 'register') => void;
  onEnterWorkbench: () => void;
}) {
  const [activeTab, setActiveTab] = useState<string>('pricing');

  const { data: preview } = useQuery({
    queryKey: ['public-summary'],
    queryFn: bondxApi.getPublicSummary,
    retry: 0,
  });

  const portfolioValUsd = preview?.portfolio_value ?? 621447.23;
  const portfolioValDisplay = convertCurrencyAmount(portfolioValUsd, 'USD', displayCurrency);
  const totalBonds = preview?.total_bonds ?? 12;
  const benchClean = preview?.benchmark_clean_price ?? 98.858;
  const benchCleanDisplay = convertCurrencyAmount(benchClean, 'USD', displayCurrency);
  const benchYtm = preview ? (preview.benchmark_ytm * 100).toFixed(2) : '4.40';
  const benchDur = preview?.benchmark_mod_duration ?? 7.438;
  const sym = displayCurrency === 'INR' ? '₹' : '$';

  const activeInfo = NAV_TABS.find((t) => t.id === activeTab);

  const handlePrimaryAction = () => {
    if (currentUser) onEnterWorkbench();
    else onOpenAuth('login');
  };

  return (
    <div className="min-h-screen w-full bg-[#060910] p-2 sm:p-4 md:p-6">
      <div className="bondx-aurora-canvas relative mx-auto flex min-h-[calc(100vh-1rem)] max-w-[1440px] flex-col justify-between overflow-hidden rounded-[26px] border border-white/[0.08] shadow-[0_30px_120px_rgba(0,0,0,0.85)] sm:min-h-[calc(100vh-2rem)] md:min-h-[calc(100vh-3rem)]">
        {/* Vertical Fluted Glass Ribbed Columns */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 grid grid-cols-10 sm:grid-cols-[repeat(16,minmax(0,1fr))] md:grid-cols-[repeat(20,minmax(0,1fr))]"
        >
          {FLUTED_COLUMNS.map((_, idx) => (
            <div key={idx} className="bondx-fluted-column h-full w-full" />
          ))}
        </div>

        {/* Subtle Film Grain */}
        <div
          aria-hidden="true"
          className="bondx-grain pointer-events-none absolute inset-0 opacity-[0.045]"
        />

        {/* Top Navigation Bar */}
        <header className="anim-fade-down relative z-20 flex items-center justify-between px-5 pt-5 sm:px-10 sm:pt-7">
          <div className="flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-teal-300/30 bg-teal-400/10 text-teal-300 shadow-[0_0_20px_rgba(45,212,191,0.25)]">
              <Sparkles className="h-3.5 w-3.5" />
            </div>
            <span className="text-[15px] font-medium tracking-tight text-white">bondx</span>
          </div>

          <nav className="hidden items-center gap-1 rounded-full border border-white/10 bg-white/[0.03] p-1 backdrop-blur-md md:flex">
            {NAV_TABS.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`rounded-full px-4 py-1.5 text-xs font-medium transition ${active
                      ? 'bg-white/[0.09] text-white shadow-inner'
                      : 'text-slate-400 hover:text-slate-200'
                    }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-3">
            <div className="hidden items-center rounded-full border border-white/15 bg-white/[0.04] p-0.5 text-[11px] font-medium backdrop-blur-md sm:inline-flex">
              {(['USD', 'INR'] as const).map((ccy) => (
                <button
                  key={ccy}
                  type="button"
                  onClick={() => onChangeCurrency(ccy)}
                  className={`rounded-full px-2.5 py-1 transition ${
                    displayCurrency === ccy
                      ? 'bg-white text-slate-950'
                      : 'text-slate-300 hover:text-white'
                  }`}
                >
                  {ccy === 'INR' ? '₹ INR' : '$ USD'}
                </button>
              ))}
            </div>

            {currentUser ? (
              <button
                onClick={onEnterWorkbench}
                className="rounded-full border border-teal-300/30 bg-teal-400/10 px-4 py-2 text-xs font-medium text-teal-200 transition hover:bg-teal-400/20"
              >
                {currentUser.full_name} ({currentUser.role})
              </button>
            ) : (
              <button
                onClick={() => onOpenAuth('register')}
                className="rounded-full border border-white/15 bg-white/[0.04] px-5 py-2 text-xs font-medium text-white backdrop-blur-md transition hover:border-white/30 hover:bg-white/[0.1]"
              >
                Register now
              </button>
            )}
          </div>
        </header>

        {/* Center Hero Typography + Glowing Pill CTA */}
        <main className="relative z-20 mx-auto flex max-w-2xl flex-col items-center px-5 pt-10 text-center sm:pt-14">
          <div className="anim-fade-down inline-flex items-center gap-2 rounded-full border border-teal-400/20 bg-[#0A1F26]/75 px-4 py-1 text-[11px] font-medium text-teal-200/85 backdrop-blur-md">
            <span>Safe and deterministic tools</span>
          </div>

          <h1 className="anim-blur-1 mt-6 text-4xl font-medium tracking-[-0.03em] text-white sm:text-[58px] sm:leading-[1.06]">
            High-Precision
            <br />
            Bond Pricing Engine
          </h1>

          <p className="anim-blur-2 mt-5 max-w-md text-xs leading-relaxed text-slate-200/85 sm:text-sm">
            {activeInfo?.summary ||
              'Step into a platform built to transform how you value bonds, solve yields, and manage institutional fixed-income risk.'}
          </p>

          {/* Outer frosted ring + pure white pill CTA with dark arrow circle */}
          <div className="anim-blur-3 mt-7">
            <div className="inline-flex rounded-full bg-white/20 p-1.5 shadow-[0_0_55px_rgba(45,212,191,0.32)] backdrop-blur-md transition hover:bg-white/25">
              <button
                onClick={handlePrimaryAction}
                className="group flex items-center gap-3.5 rounded-full bg-white py-2 pl-5 pr-2 text-xs font-medium text-slate-950 transition sm:text-sm"
              >
                <span>Get started</span>
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-950 text-white transition-transform group-hover:translate-x-0.5">
                  <ArrowRight className="h-4 w-4" />
                </span>
              </button>
            </div>
          </div>
        </main>

        {/* Bottom Floating Glass Widget Cluster with Curved Blue Connector Lines */}
        <section className="anim-rise-card relative z-20 mx-auto mt-10 w-full max-w-4xl px-4 pb-0 sm:mt-12">
          {/* Desktop SVG Connector Lines */}
          <svg
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 top-7 hidden h-32 w-full md:block"
            viewBox="0 0 900 130"
            fill="none"
          >
            <path
              d="M 280 18 L 135 18 Q 115 18 115 38 L 115 62"
              stroke="rgba(96, 165, 250, 0.35)"
              strokeWidth="1"
            />
            <path
              d="M 620 18 L 765 18 Q 785 18 785 38 L 785 62"
              stroke="rgba(96, 165, 250, 0.35)"
              strokeWidth="1"
            />
          </svg>

          <div className="relative flex flex-col items-center justify-center gap-4 md:flex-row md:items-end md:gap-8">
            {/* Left Floating Mini Card */}
            <div className="order-2 w-full max-w-[200px] rounded-xl border border-blue-400/20 bg-[#08102D]/75 px-4 py-3 backdrop-blur-xl shadow-[0_12px_40px_rgba(0,0,0,0.45)] md:order-1 md:mb-6">
              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-1.5 text-[10px] text-slate-400">
                    <span className="h-1.5 w-1.5 rounded-full bg-teal-400" />
                    <span>UST 10Y Clean ({displayCurrency})</span>
                  </div>
                  <div className="mt-1 font-mono text-sm font-medium tabular-nums text-white">
                    {fmtCurrency(benchCleanDisplay, displayCurrency, 2)}
                  </div>
                </div>
                <div className="flex h-6 w-6 items-center justify-center rounded-full border border-white/15 bg-white/[0.06] text-[10px] font-semibold text-blue-200">
                  {sym}
                </div>
              </div>
            </div>

            {/* Center Elevated Cobalt-Indigo Glass Card */}
            <div className="order-1 w-full max-w-[390px] rounded-t-2xl border border-b-0 border-blue-300/30 bg-gradient-to-b from-blue-500/60 via-indigo-700/50 to-[#060B22]/95 p-5 pb-7 shadow-[0_-10px_80px_rgba(37,99,235,0.45)] backdrop-blur-2xl md:order-2">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-white">Institutional Bond Desk</span>
                <div className="flex items-center gap-1.5">
                  <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-[10px] font-medium text-white">
                    {totalBonds} bonds
                  </span>
                  <button
                    onClick={handlePrimaryAction}
                    className="flex h-6 w-6 items-center justify-center rounded-full bg-white text-slate-950 transition hover:scale-105"
                    title="Open Workbench"
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                  <MoreVertical className="h-3.5 w-3.5 text-white/60" />
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between gap-3 rounded-xl border border-white/15 bg-[#060C26]/75 p-4">
                <div>
                  <div className="text-[11px] text-slate-300">
                    Portfolio value <span className="text-emerald-400">+4.25%</span>
                  </div>
                  <div className="mt-2 font-mono text-2xl font-normal tracking-tight tabular-nums text-white sm:text-[26px]">
                    {fmtCurrency(portfolioValDisplay, displayCurrency, 2)}
                  </div>
                  {displayCurrency === 'INR' && (
                    <div className="mt-0.5 text-[10px] text-slate-400">
                      Indicative FX: 1 USD = ₹84.50
                    </div>
                  )}
                </div>

                {/* Inner Cyan-Blue Digital Card */}
                <div className="flex h-20 w-28 shrink-0 flex-col justify-between rounded-lg border border-white/25 bg-gradient-to-br from-teal-300/80 via-cyan-400/65 to-blue-600/90 p-2.5 text-white shadow-lg">
                  <div className="flex items-center justify-between text-[9px] font-medium opacity-90">
                    <span>YTM Solver</span>
                    <Shield className="h-3 w-3" />
                  </div>
                  <div className="font-mono text-xs font-semibold tabular-nums">
                    {benchYtm}% ••••
                  </div>
                </div>
              </div>
            </div>

            {/* Right Floating Mini Card */}
            <div className="order-3 w-full max-w-[200px] rounded-xl border border-blue-400/20 bg-[#08102D]/75 px-4 py-3 backdrop-blur-xl shadow-[0_12px_40px_rgba(0,0,0,0.45)] md:mb-6">
              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-1.5 text-[10px] text-slate-400">
                    <span className="h-1.5 w-1.5 rounded-full bg-blue-400" />
                    <span>Mod. Duration</span>
                  </div>
                  <div className="mt-1 font-mono text-sm font-medium tabular-nums text-white">
                    {benchDur.toFixed(3)} yrs
                  </div>
                </div>
                <div className="flex h-6 w-6 items-center justify-center rounded-full border border-white/15 bg-white/[0.06] text-blue-200">
                  <Activity className="h-3 w-3" />
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
