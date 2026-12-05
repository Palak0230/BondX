import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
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
import { Badge, Button, Card, NoticeBanner, SectionHeader, inputClassName } from '../components/ui';
import { fmtNum, fmtPct } from '../utils/format';

const COLORS = ['#0ea5e9', '#10b981', '#f59e0b', '#a855f7', '#f43f5e'];

export function YieldCurvePage() {
  const queryClient = useQueryClient();
  const [currency, setCurrency] = useState('');
  const [interp, setInterp] = useState<'LINEAR' | 'LOG_LINEAR_DF'>('LINEAR');
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [showCreate, setShowCreate] = useState(false);

  const [newName, setNewName] = useState('USD Custom Curve (Simulated)');
  const [newCurrency, setNewCurrency] = useState('USD');
  const [newPointsText, setNewPointsText] = useState('0.5:6M:0.043, 1:1Y:0.042, 2:2Y:0.041, 5:5Y:0.043, 10:10Y:0.045, 30:30Y:0.047');

  const { data: curves, isLoading } = useQuery({
    queryKey: ['yield-curves', currency, interp],
    queryFn: () => bondxApi.listYieldCurves(currency || undefined, interp),
  });

  const createMutation = useMutation({
    mutationFn: () => {
      const points = newPointsText.split(',').map((seg) => {
        const [t, lbl, y] = seg.trim().split(':');
        return {
          tenor_years: Number(t),
          tenor_label: lbl,
          yield_rate: Number(y),
        };
      });
      return bondxApi.createYieldCurve({
        name: newName,
        currency: newCurrency,
        curve_date: '2026-12-05',
        interpolation_method: interp,
        data_source: 'User Simulated Curve',
        is_synthetic: true,
        points,
      });
    },
    onSuccess: () => {
      setShowCreate(false);
      queryClient.invalidateQueries({ queryKey: ['yield-curves'] });
    },
  });

  const activeCurves =
    curves && curves.length > 0
      ? selectedIds.length > 0
        ? curves.filter((c) => selectedIds.includes(c.id))
        : curves.slice(0, 3)
      : [];

  const gridTenors = activeCurves[0]?.interpolated_grid.map((p) => p.tenor_label) || [];
  const chartData = gridTenors.map((label, idx) => {
    const row: Record<string, string | number> = { tenor: label };
    activeCurves.forEach((c) => {
      const pt = c.interpolated_grid[idx];
      if (pt) {
        row[c.name] = Number((pt.yield_rate * 100).toFixed(3));
      }
    });
    return row;
  });

  const toggleCurve = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Yield Curve & Term Structure"
        subtitle="Multi-currency benchmark curves, historical snapshots, and Linear vs. Log-Linear Discount Factor interpolation."
        action={
          <div className="flex flex-wrap gap-2">
            <select
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All Currencies</option>
              <option value="USD">USD</option>
              <option value="INR">INR</option>
              <option value="EUR">EUR</option>
            </select>
            <select
              value={interp}
              onChange={(e) => setInterp(e.target.value as 'LINEAR' | 'LOG_LINEAR_DF')}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="LINEAR">Linear Yield Interpolation</option>
              <option value="LOG_LINEAR_DF">Log-Linear Discount Factor</option>
            </select>
            <Button variant="secondary" onClick={() => setShowCreate((v) => !v)}>
              + Add Curve
            </Button>
          </div>
        }
      />

      <NoticeBanner tone="warning" title="Synthetic Market Data Source">
        Seeded yield curves originate from the replaceable BondX Synthetic Market Provider (Demo) for analytical modeling and historical comparison.
      </NoticeBanner>

      {showCreate && (
        <Card>
          <h3 className="mb-3 text-sm font-semibold">Create Custom Synthetic Curve</h3>
          <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
            <input value={newName} onChange={(e) => setNewName(e.target.value)} className={inputClassName} placeholder="Curve Name" />
            <input value={newCurrency} onChange={(e) => setNewCurrency(e.target.value)} className={inputClassName} placeholder="Currency" />
            <input value={newPointsText} onChange={(e) => setNewPointsText(e.target.value)} className={inputClassName} placeholder="tenor:label:yield, ..." />
          </div>
          <div className="mt-3 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button onClick={() => createMutation.mutate()} disabled={createMutation.isPending}>
              Save Yield Curve
            </Button>
          </div>
        </Card>
      )}

      <Card>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-500">Compare Curves:</span>
          {curves?.map((c) => {
            const active = activeCurves.some((ac) => ac.id === c.id);
            return (
              <button
                key={c.id}
                onClick={() => toggleCurve(c.id)}
                className={`rounded-full border px-2.5 py-1 text-xs transition-colors ${
                  active
                    ? 'border-sky-500 bg-sky-500/15 text-sky-500'
                    : 'border-slate-300 text-slate-500 dark:border-slate-700'
                }`}
              >
                {c.name} ({c.curve_date})
              </button>
            );
          })}
        </div>

        <div className="h-80 w-full">
          {isLoading ? (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">Loading curves...</div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="tenor" tick={{ fontSize: 11 }} />
                <YAxis unit="%" domain={['auto', 'auto']} tick={{ fontSize: 11 }} width={52} />
                <Tooltip
                  formatter={(v: number) => `${v.toFixed(3)}%`}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                {activeCurves.map((c, idx) => (
                  <Line
                    key={c.id}
                    type="monotone"
                    dataKey={c.name}
                    stroke={COLORS[idx % COLORS.length]}
                    strokeWidth={2.2}
                    dot={{ r: 3 }}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </Card>

      {activeCurves[0] && (
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold">
              Curve Nodes & Discount Factors — {activeCurves[0].name}
            </h3>
            <Badge variant="warning">{activeCurves[0].data_source}</Badge>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs tabular-nums">
              <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-3 py-2">Tenor</th>
                  <th className="px-3 py-2 text-right">Years</th>
                  <th className="px-3 py-2 text-right">Spot Yield</th>
                  <th className="px-3 py-2 text-right">Discount Factor</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {activeCurves[0].interpolated_grid.map((pt) => (
                  <tr key={pt.tenor_label}>
                    <td className="px-3 py-1.5 font-semibold">{pt.tenor_label}</td>
                    <td className="px-3 py-1.5 text-right">{fmtNum(pt.tenor_years, 2)}</td>
                    <td className="px-3 py-1.5 text-right text-sky-500">{fmtPct(pt.yield_rate, 3)}</td>
                    <td className="px-3 py-1.5 text-right">{fmtNum(pt.discount_factor, 8)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
