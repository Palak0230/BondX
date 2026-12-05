import React, { useEffect, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { bondxApi } from '../services/api';
import { Button, Card, SectionHeader, StatCard } from '../components/ui';
import { fmtNum, fmtPct } from '../utils/format';
import type { RateShockSimulationResponse } from '../types/bond';

const PRESETS = [-200, -100, -50, -25, 25, 50, 100, 200];

export function MarketSimulationPage() {
  const { data: bonds } = useQuery({
    queryKey: ['bonds-sim'],
    queryFn: () => bondxApi.listBonds({ page: 1, page_size: 100 }),
  });

  const [bondId, setBondId] = useState<number>(1);
  const [shockBps, setShockBps] = useState<number>(100);
  const [result, setResult] = useState<RateShockSimulationResponse | null>(null);

  useEffect(() => {
    if (bonds?.items.length && !bonds.items.some((b) => b.id === bondId)) {
      setBondId(bonds.items[0].id);
    }
  }, [bonds, bondId]);

  const mutation = useMutation({
    mutationFn: (bps: number) =>
      bondxApi.simulateRateShock({ bond_id: bondId, shock_bps: bps }),
    onSuccess: (res) => setResult(res),
  });

  useEffect(() => {
    if (bondId) {
      mutation.mutate(shockBps);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bondId]);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Market Rate-Shock Simulation"
        subtitle="Modify parallel market yield assumptions and immediately revalue bond price and second-order risk."
      />

      <Card>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-500">
              Target Bond Instrument
            </label>
            <select
              value={bondId}
              onChange={(e) => setBondId(Number(e.target.value))}
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              {bonds?.items.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.isin} — {b.bond_name} (Base YTM {fmtPct(b.market_yield, 2)})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-500">
              Parallel Yield Shock: <span className="font-mono font-bold text-sky-500">{shockBps > 0 ? `+${shockBps}` : shockBps} bps</span>
            </label>
            <input
              type="range"
              min={-300}
              max={300}
              step={5}
              value={shockBps}
              onChange={(e) => setShockBps(Number(e.target.value))}
              className="mt-2 w-full accent-sky-600"
            />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {PRESETS.map((bps) => (
                <button
                  key={bps}
                  onClick={() => {
                    setShockBps(bps);
                    mutation.mutate(bps);
                  }}
                  className={`rounded border px-2 py-0.5 font-mono text-[11px] ${
                    shockBps === bps
                      ? 'border-sky-500 bg-sky-500/15 text-sky-500'
                      : 'border-slate-300 text-slate-500 dark:border-slate-700'
                  }`}
                >
                  {bps > 0 ? `+${bps}` : bps}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-end">
            <Button className="w-full" onClick={() => mutation.mutate(shockBps)} disabled={mutation.isPending}>
              {mutation.isPending ? 'Revaluing...' : 'Run Rate Shock Scenario'}
            </Button>
          </div>
        </div>
      </Card>

      {result && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <StatCard label="Base Yield → Shocked Yield" value={`${fmtPct(result.base_yield, 2)} → ${fmtPct(result.shocked_yield, 2)}`} />
            <StatCard
              label="Before → After Dirty Price"
              value={`${fmtNum(result.before_dirty_price, 4)} → ${fmtNum(result.after_dirty_price, 4)}`}
              tone="sky"
            />
            <StatCard
              label="Mark-to-Market Impact"
              value={`${result.price_change >= 0 ? '+' : ''}${fmtNum(result.price_change, 4)}`}
              subvalue={`${result.pct_change >= 0 ? '+' : ''}${fmtNum(result.pct_change, 3)}%`}
              tone={result.price_change >= 0 ? 'emerald' : 'amber'}
            />
            <StatCard
              label="Duration Shift"
              value={`${fmtNum(result.before_duration, 3)} → ${fmtNum(result.after_duration, 3)}`}
              subvalue={`DV01: ${fmtNum(result.before_dv01, 4)} → ${fmtNum(result.after_dv01, 4)}`}
            />
          </div>

          <Card>
            <h3 className="mb-3 text-sm font-semibold">Before & After Valuation Comparison</h3>
            <table className="w-full text-left font-mono text-xs tabular-nums">
              <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-3 py-2">Metric</th>
                  <th className="px-3 py-2 text-right">Before Shock</th>
                  <th className="px-3 py-2 text-right">After Shock ({result.shock_bps > 0 ? `+${result.shock_bps}` : result.shock_bps} bps)</th>
                  <th className="px-3 py-2 text-right">Delta</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                <tr>
                  <td className="px-3 py-2">Clean Price</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.before_clean_price, 6)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.after_clean_price, 6)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.after_clean_price - result.before_clean_price, 6)}</td>
                </tr>
                <tr>
                  <td className="px-3 py-2">Dirty Price</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.before_dirty_price, 6)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.after_dirty_price, 6)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.price_change, 6)}</td>
                </tr>
                <tr>
                  <td className="px-3 py-2">Modified Duration</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.before_duration, 4)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.after_duration, 4)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.after_duration - result.before_duration, 4)}</td>
                </tr>
                <tr>
                  <td className="px-3 py-2">Convexity</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.before_convexity, 4)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.after_convexity, 4)}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(result.after_convexity - result.before_convexity, 4)}</td>
                </tr>
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
