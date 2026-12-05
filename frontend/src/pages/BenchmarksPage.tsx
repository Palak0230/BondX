import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { bondxApi } from '../services/api';
import { Badge, Button, Card, SectionHeader } from '../components/ui';
import { fmtNum } from '../utils/format';

export function BenchmarksPage({ userRole = 'ADMIN' }: { userRole?: string }) {
  const isAdmin = userRole === 'ADMIN';
  const queryClient = useQueryClient();
  const [workloadSize, setWorkloadSize] = useState(1000);

  const { data: benchmarks, isLoading } = useQuery({
    queryKey: ['benchmarks'],
    queryFn: bondxApi.getBenchmarks,
  });

  const runMutation = useMutation({
    mutationFn: () => bondxApi.runLiveBenchmark(workloadSize),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['benchmarks'] }),
  });

  const chartData = (benchmarks || [])
    .slice(0, 12)
    .reverse()
    .map((b) => ({
      label: `${b.workload_size} (${b.engine_mode})`,
      throughput: Math.round(b.throughput_bonds_per_sec),
      totalMs: Number(b.total_time_ms.toFixed(2)),
    }));

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Performance Benchmarks"
        subtitle="Empirical throughput and p50/p95/p99 latency measurements comparing the Reference loop vs. Optimized Vectorized NumPy engine."
        action={
          <div className="flex items-center gap-2">
            <select
              value={workloadSize}
              onChange={(e) => setWorkloadSize(Number(e.target.value))}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            >
              <option value={100}>100 Bonds</option>
              <option value={1000}>1,000 Bonds</option>
              <option value={5000}>5,000 Bonds</option>
              <option value={10000}>10,000 Bonds</option>
            </select>
            <Button
              onClick={() => runMutation.mutate()}
              disabled={!isAdmin || runMutation.isPending}
              title={!isAdmin ? 'Admin role required to trigger live benchmarks' : undefined}
            >
              {runMutation.isPending ? 'Benchmarking...' : isAdmin ? 'Run Live Benchmark' : 'Admin Only'}
            </Button>
          </div>
        }
      />

      <Card>
        <h3 className="mb-3 text-sm font-semibold">Measured Throughput (Bonds / Second)</h3>
        {chartData.length === 0 ? (
          <div className="py-12 text-center text-xs text-slate-500">
            No benchmark runs recorded yet. Click &quot;Run Live Benchmark&quot; to measure real local throughput.
          </div>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '12px' }} />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="throughput" fill="#0ea5e9" name="Throughput (bonds/sec)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>

      <Card>
        <h3 className="mb-3 text-sm font-semibold">Recorded Benchmark Runs</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs tabular-nums">
            <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="px-2 py-2">Run</th>
                <th className="px-2 py-2">Mode</th>
                <th className="px-2 py-2 text-right">Size</th>
                <th className="px-2 py-2 text-right">Total (ms)</th>
                <th className="px-2 py-2 text-right">Throughput</th>
                <th className="px-2 py-2 text-right">p50 (ms)</th>
                <th className="px-2 py-2 text-right">p95 (ms)</th>
                <th className="px-2 py-2 text-right">p99 (ms)</th>
                <th className="px-2 py-2 text-right">RSS (MB)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {isLoading && (
                <tr>
                  <td colSpan={9} className="py-6 text-center text-slate-500">
                    Loading benchmark telemetry...
                  </td>
                </tr>
              )}
              {benchmarks?.map((b) => (
                <tr key={b.id}>
                  <td className="px-2 py-1.5 font-sans font-medium">{b.run_name}</td>
                  <td className="px-2 py-1.5">
                    <Badge variant={b.engine_mode === 'optimized' ? 'success' : 'neutral'}>
                      {b.engine_mode}
                    </Badge>
                  </td>
                  <td className="px-2 py-1.5 text-right">{b.workload_size}</td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(b.total_time_ms, 2)}</td>
                  <td className="px-2 py-1.5 text-right font-semibold text-sky-500">
                    {fmtNum(b.throughput_bonds_per_sec, 1)} /s
                  </td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(b.p50_ms, 3)}</td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(b.p95_ms, 3)}</td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(b.p99_ms, 3)}</td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(b.memory_mb, 1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
