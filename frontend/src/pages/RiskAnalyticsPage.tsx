import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { bondxApi } from '../services/api';
import { Card, SectionHeader, StatCard } from '../components/ui';
import { fmtNum, fmtPct } from '../utils/format';

export function RiskAnalyticsPage() {
  const { data: bonds } = useQuery({
    queryKey: ['bonds-risk'],
    queryFn: () => bondxApi.listBonds({ page: 1, page_size: 100 }),
  });

  const [bondId, setBondId] = useState<number>(1);
  useEffect(() => {
    if (bonds?.items.length && !bonds.items.some((b) => b.id === bondId)) {
      setBondId(bonds.items[0].id);
    }
  }, [bonds, bondId]);

  const { data: risk, isLoading } = useQuery({
    queryKey: ['risk-analytics', bondId],
    queryFn: () => bondxApi.getRiskAnalytics({ bond_id: bondId }),
    enabled: Boolean(bondId),
  });

  const priceYieldData = (risk?.price_yield_curve || []).map((p) => ({
    yieldPct: Number((p.yield_rate * 100).toFixed(2)),
    dirtyPrice: Number(p.dirty_price.toFixed(4)),
    cleanPrice: Number(p.clean_price.toFixed(4)),
  }));

  const shockChartData = (risk?.shock_scenarios || []).map((s) => ({
    shock: `${s.shock_bps > 0 ? '+' : ''}${s.shock_bps}bp`,
    actual: Number(s.actual_price_change.toFixed(4)),
    durOnly: Number(s.duration_approx_change.toFixed(4)),
    durConv: Number(s.duration_convexity_approx_change.toFixed(4)),
  }));

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Risk Analytics & Sensitivity"
        subtitle="Macaulay/Modified/Dollar duration, DV01, convexity, price-yield curvature, and Taylor shock decomposition."
        action={
          <select
            value={bondId}
            onChange={(e) => setBondId(Number(e.target.value))}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            {bonds?.items.map((b) => (
              <option key={b.id} value={b.id}>
                {b.isin} — {b.bond_name}
              </option>
            ))}
          </select>
        }
      />

      {isLoading && <div className="py-8 text-center text-sm text-slate-500">Computing sensitivities...</div>}

      {risk && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
            <StatCard label="Macaulay Duration" value={`${fmtNum(risk.macaulay_duration, 4)} yrs`} />
            <StatCard label="Modified Duration" value={`${fmtNum(risk.modified_duration, 4)} yrs`} tone="sky" />
            <StatCard label="Dollar Duration" value={fmtNum(risk.dollar_duration, 4)} />
            <StatCard label="DV01 (1 bp)" value={fmtNum(risk.dv01, 5)} tone="amber" />
            <StatCard label="Convexity" value={fmtNum(risk.convexity, 3)} tone="emerald" />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <h3 className="mb-3 text-sm font-semibold">Price vs. Yield Curve (Convexity Profile)</h3>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={priceYieldData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                    <XAxis dataKey="yieldPct" unit="%" tick={{ fontSize: 11 }} />
                    <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '12px' }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Line type="monotone" dataKey="dirtyPrice" stroke="#0ea5e9" strokeWidth={2.2} name="Dirty Price" dot={false} />
                    <Line type="monotone" dataKey="cleanPrice" stroke="#10b981" strokeWidth={2} name="Clean Price" dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card>
              <h3 className="mb-3 text-sm font-semibold">Yield Shock Impact: Exact Repricing vs. Duration/Convexity</h3>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={shockChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                    <XAxis dataKey="shock" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '12px' }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Bar dataKey="actual" fill="#0ea5e9" name="Actual Change" />
                    <Bar dataKey="durOnly" fill="#f59e0b" name="Duration Linear Approx" />
                    <Bar dataKey="durConv" fill="#10b981" name="Dur + Convexity Approx" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <Card>
            <h3 className="mb-3 text-sm font-semibold">Standard Yield Shock Scenario Matrix (-200 to +200 bps)</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-xs tabular-nums">
                <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                  <tr>
                    <th className="px-2 py-2">Shock</th>
                    <th className="px-2 py-2 text-right">Shocked YTM</th>
                    <th className="px-2 py-2 text-right">Shocked Dirty</th>
                    <th className="px-2 py-2 text-right">Actual ΔP</th>
                    <th className="px-2 py-2 text-right">Actual %</th>
                    <th className="px-2 py-2 text-right">Dur Approx</th>
                    <th className="px-2 py-2 text-right">Dur+Conv Approx</th>
                    <th className="px-2 py-2 text-right">Residual</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {risk.shock_scenarios.map((s) => (
                    <tr key={s.shock_bps}>
                      <td className="px-2 py-1.5 font-semibold">
                        {s.shock_bps > 0 ? `+${s.shock_bps}` : s.shock_bps} bps
                      </td>
                      <td className="px-2 py-1.5 text-right">{fmtPct(s.shocked_yield, 3)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(s.shocked_dirty_price, 4)}</td>
                      <td
                        className={`px-2 py-1.5 text-right font-semibold ${
                          s.actual_price_change >= 0 ? 'text-emerald-500' : 'text-rose-500'
                        }`}
                      >
                        {s.actual_price_change >= 0 ? '+' : ''}
                        {fmtNum(s.actual_price_change, 4)}
                      </td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(s.actual_pct_change, 3)}%</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(s.duration_approx_change, 4)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(s.duration_convexity_approx_change, 4)}</td>
                      <td className="px-2 py-1.5 text-right text-slate-500">{fmtNum(s.approximation_error, 5)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
