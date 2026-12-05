import React, { useEffect, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { bondxApi } from '../services/api';
import { Button, Card, SectionHeader, StatCard } from '../components/ui';
import { convertCurrencyAmount, fmtCurrency, fmtNum, fmtPct, type DisplayCurrency } from '../utils/format';
import type { PortfolioAnalyticsResponse } from '../types/bond';

export function PortfolioAnalyticsPage({ displayCurrency = 'USD' }: { displayCurrency?: DisplayCurrency }) {
  const { data: bonds } = useQuery({
    queryKey: ['bonds-portfolio'],
    queryFn: () => bondxApi.listBonds({ page: 1, page_size: 50 }),
  });

  const { data: savedPortfolios } = useQuery({
    queryKey: ['saved-portfolios'],
    queryFn: bondxApi.listPortfolios,
  });

  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [portfolioName, setPortfolioName] = useState('Custom Institutional Portfolio');
  const [result, setResult] = useState<PortfolioAnalyticsResponse | null>(null);

  useEffect(() => {
    if (savedPortfolios && savedPortfolios.length > 0 && !result) {
      setResult(savedPortfolios[0]);
      const initQ: Record<number, number> = {};
      savedPortfolios[0].holdings.forEach((h) => {
        initQ[h.bond_id] = h.quantity;
      });
      setQuantities(initQ);
    }
  }, [savedPortfolios, result]);

  const mutation = useMutation({
    mutationFn: (savePortfolio: boolean) => {
      const holdings = Object.entries(quantities)
        .filter(([, q]) => q > 0)
        .map(([id, q]) => ({ bond_id: Number(id), quantity: q }));
      return bondxApi.analyzePortfolio({
        portfolio_name: portfolioName,
        save_portfolio: savePortfolio,
        base_currency: displayCurrency,
        holdings,
      });
    },
    onSuccess: (res) => setResult(res),
  });

  const cfChart = (result?.cashflow_distribution || []).slice(0, 24);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Portfolio Analytics"
        subtitle="Market-value-weighted fixed-income aggregation, duration, convexity, DV01, and cash-flow bucketing."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <h2 className="mb-3 text-sm font-semibold">Select Holdings & Quantities</h2>
          <input
            value={portfolioName}
            onChange={(e) => setPortfolioName(e.target.value)}
            className="mb-3 w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
          />
          <div className="max-h-80 space-y-2 overflow-y-auto pr-1 text-xs">
            {bonds?.items.map((b) => (
              <div
                key={b.id}
                className="flex items-center justify-between gap-2 rounded border border-slate-200 px-2.5 py-2 dark:border-slate-800"
              >
                <div className="min-w-0">
                  <div className="truncate font-medium">{b.bond_name}</div>
                  <div className="font-mono text-[11px] text-slate-500">
                    {b.isin} • {b.currency} • YTM {fmtPct(b.market_yield, 2)}
                  </div>
                </div>
                <input
                  type="number"
                  min={0}
                  step={100}
                  value={quantities[b.id] ?? 0}
                  onChange={(e) =>
                    setQuantities((prev) => ({
                      ...prev,
                      [b.id]: Math.max(0, Number(e.target.value)),
                    }))
                  }
                  className="w-24 rounded border border-slate-300 bg-white px-2 py-1 text-right font-mono dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
            ))}
          </div>
          {mutation.isError && (
            <div className="mt-2 text-xs text-rose-500">{(mutation.error as Error).message}</div>
          )}
          <div className="mt-4 flex gap-2">
            <Button className="flex-1" onClick={() => mutation.mutate(false)} disabled={mutation.isPending}>
              Analyze Portfolio
            </Button>
            <Button variant="secondary" onClick={() => mutation.mutate(true)} disabled={mutation.isPending}>
              Save & Analyze
            </Button>
          </div>
        </Card>

        <div className="space-y-6 lg:col-span-7">
          {result && (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <StatCard
                  label={`Total Market Value (${displayCurrency})`}
                  value={fmtCurrency(
                    convertCurrencyAmount(result.total_market_value, 'USD', displayCurrency),
                    displayCurrency,
                    2,
                  )}
                  subvalue={`Clean: ${fmtCurrency(
                    convertCurrencyAmount(result.total_clean_value, 'USD', displayCurrency),
                    displayCurrency,
                    2,
                  )}`}
                  tone="emerald"
                />
                <StatCard
                  label="Weighted Avg Coupon / Yield"
                  value={`${fmtPct(result.weighted_average_coupon, 2)} / ${fmtPct(result.weighted_average_yield, 2)}`}
                />
                <StatCard
                  label="Portfolio Duration"
                  value={`${fmtNum(result.portfolio_modified_duration, 3)} yrs`}
                  subvalue={`Mac: ${fmtNum(result.portfolio_macaulay_duration, 3)} yrs`}
                  tone="sky"
                />
                <StatCard label="Portfolio Convexity" value={fmtNum(result.portfolio_convexity, 3)} />
                <StatCard
                  label={`Portfolio DV01 (${displayCurrency})`}
                  value={fmtCurrency(
                    convertCurrencyAmount(result.portfolio_dv01, 'USD', displayCurrency),
                    displayCurrency,
                    2,
                  )}
                  subvalue="Per 1 bp parallel shift"
                  tone="amber"
                />
                <StatCard
                  label={`Accrued Interest (${displayCurrency})`}
                  value={fmtCurrency(
                    convertCurrencyAmount(result.total_accrued_interest, 'USD', displayCurrency),
                    displayCurrency,
                    2,
                  )}
                />
              </div>

              <Card>
                <h3 className="mb-3 text-sm font-semibold">Projected Cash-Flow Distribution (Next 24 Buckets)</h3>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={cfChart}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                      <XAxis dataKey="period_label" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0f172a',
                          borderColor: '#334155',
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="coupon_total" stackId="a" fill="#0ea5e9" name="Coupon" />
                      <Bar dataKey="principal_total" stackId="a" fill="#10b981" name="Principal" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card>
                <h3 className="mb-3 text-sm font-semibold">Holdings Breakdown</h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left font-mono text-xs tabular-nums">
                    <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                      <tr>
                        <th className="px-2 py-2">ISIN</th>
                        <th className="px-2 py-2 text-right">Qty</th>
                        <th className="px-2 py-2 text-right">Dirty Px</th>
                        <th className="px-2 py-2 text-right">Market Val</th>
                        <th className="px-2 py-2 text-right">Weight</th>
                        <th className="px-2 py-2 text-right">Mod Dur</th>
                        <th className="px-2 py-2 text-right">DV01</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {result.holdings.map((h) => (
                        <tr key={h.bond_id}>
                          <td className="px-2 py-1.5 text-sky-500">{h.isin}</td>
                          <td className="px-2 py-1.5 text-right">{fmtNum(h.quantity, 0)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtCurrency(h.dirty_price, h.currency, 4)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtCurrency(h.market_value, h.currency, 2)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtPct(h.weight, 2)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtNum(h.modified_duration, 3)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtNum(h.dv01, 2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
