import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { bondxApi } from '../services/api';
import { Badge, Card, NoticeBanner, SectionHeader, StatCard } from '../components/ui';
import { convertCurrencyAmount, fmtCurrency, fmtNum, fmtPct, type DisplayCurrency } from '../utils/format';

export function OverviewPage({ displayCurrency = 'USD' }: { displayCurrency?: DisplayCurrency }) {
  const navigate = useNavigate();
  const { data, isLoading, error } = useQuery({
    queryKey: ['overview'],
    queryFn: bondxApi.getOverview,
    refetchInterval: 15000,
  });

  if (isLoading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading BondX telemetry...</div>;
  }
  if (error || !data) {
    return (
      <NoticeBanner tone="warning" title="Overview Unavailable">
        {(error as Error)?.message || 'Failed to load overview metrics.'}
      </NoticeBanner>
    );
  }

  const curveData = (data.primary_yield_curve?.interpolated_grid || []).map((p) => ({
    tenor: p.tenor_label,
    yieldPct: Number((p.yield_rate * 100).toFixed(3)),
  }));

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Platform Overview"
        subtitle="Real-time pricing telemetry, portfolio valuation, and synthetic benchmark curves."
        action={
          <div className="flex gap-2">
            <button
              onClick={() => navigate('/pricing')}
              className="rounded-md bg-gradient-to-r from-teal-500 to-blue-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm hover:from-teal-400 hover:to-blue-500"
            >
              Price a Bond
            </button>
            <button
              onClick={() => navigate('/bulk-pricing')}
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-white/15 dark:bg-white/[0.04] dark:text-slate-200 dark:hover:bg-white/10"
            >
              Bulk CSV Upload
            </button>
          </div>
        }
      />

      <NoticeBanner tone="info" title="Simulated Demonstration Environment">
        All seeded instruments and yield curves are clearly labelled synthetic datasets generated for quantitative evaluation and not live market feeds.
      </NoticeBanner>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Bonds Stored"
          value={String(data.total_bonds)}
          subvalue="Seeded & user instruments"
        />
        <StatCard
          label="Calculations (Success / Total)"
          value={`${data.successful_calculations} / ${data.total_calculations}`}
          subvalue="Persisted audit runs"
          tone="emerald"
        />
        <StatCard
          label="Avg Calculation Latency"
          value={`${fmtNum(data.average_latency_ms, 2)} ms`}
          subvalue="End-to-end backend execution"
          tone="sky"
        />
        <StatCard
          label={`Seeded Portfolio Value (${displayCurrency})`}
          value={fmtCurrency(
            convertCurrencyAmount(data.total_portfolio_value, 'USD', displayCurrency),
            displayCurrency,
            2,
          )}
          subvalue={
            displayCurrency === 'INR'
              ? `Indicative FX 1 USD = ₹84.50 • ${data.active_yield_curves} yield curves`
              : `${data.active_yield_curves} active yield curves`
          }
          tone="amber"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Primary Yield Curve Overview
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {data.primary_yield_curve
                  ? `${data.primary_yield_curve.name} • ${data.primary_yield_curve.data_source}`
                  : 'No yield curve available'}
              </p>
            </div>
            {data.primary_yield_curve?.is_synthetic && <Badge variant="warning">Synthetic</Badge>}
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={curveData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="tenor" tick={{ fontSize: 11 }} />
                <YAxis
                  unit="%"
                  domain={['auto', 'auto']}
                  tick={{ fontSize: 11 }}
                  width={48}
                />
                <Tooltip
                  formatter={(v: number) => [`${v.toFixed(3)}%`, 'Zero Yield']}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '6px',
                    fontSize: '12px',
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="yieldPct"
                  stroke="#0ea5e9"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Latest Pricing Activity
            </h2>
            <button
              onClick={() => navigate('/history')}
              className="text-xs font-medium text-sky-500 hover:underline"
            >
              View all
            </button>
          </div>
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {data.recent_calculations.length === 0 && (
              <div className="py-6 text-center text-xs text-slate-500">
                No pricing calculations recorded yet.
              </div>
            )}
            {data.recent_calculations.map((item) => (
              <div key={item.id} className="flex items-center justify-between py-2.5 text-xs">
                <div className="min-w-0 pr-2">
                  <div className="truncate font-medium text-slate-800 dark:text-slate-200">
                    {item.bond_identifier || `Calc #${item.id}`}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {item.calculation_type} • {fmtNum(item.latency_ms, 2)} ms
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-mono font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                    {item.clean_price !== null && item.clean_price !== undefined
                      ? fmtNum(item.clean_price, 4)
                      : item.ytm !== null && item.ytm !== undefined
                        ? fmtPct(item.ytm, 3)
                        : '—'}
                  </div>
                  <Badge variant={item.status === 'SUCCESS' ? 'success' : 'danger'}>
                    {item.status}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
