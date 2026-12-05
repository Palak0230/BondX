import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { bondxApi } from '../services/api';
import { Badge, Card, SectionHeader } from '../components/ui';
import { fmtNum, fmtPct } from '../utils/format';

export function HistoryPage() {
  const [statusFilter, setStatusFilter] = useState('');
  const { data: history, isLoading } = useQuery({
    queryKey: ['history', statusFilter],
    queryFn: () => bondxApi.getHistory(100, statusFilter || undefined),
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Calculation Audit History"
        subtitle="Deterministic valuation audit trail storing inputs, outputs, solver metrics, and latencies."
        action={
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Statuses</option>
            <option value="SUCCESS">SUCCESS</option>
            <option value="FAILED">FAILED</option>
          </select>
        }
      />

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs tabular-nums">
            <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="px-2 py-2">ID</th>
                <th className="px-2 py-2">Instrument</th>
                <th className="px-2 py-2">Type</th>
                <th className="px-2 py-2">Status</th>
                <th className="px-2 py-2 text-right">Clean Price</th>
                <th className="px-2 py-2 text-right">Dirty Price</th>
                <th className="px-2 py-2 text-right">YTM</th>
                <th className="px-2 py-2 text-right">Mod Dur</th>
                <th className="px-2 py-2 text-right">Latency</th>
                <th className="px-2 py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {isLoading && (
                <tr>
                  <td colSpan={10} className="py-6 text-center text-slate-500">
                    Loading audit log...
                  </td>
                </tr>
              )}
              {history?.map((h) => (
                <tr key={h.id}>
                  <td className="px-2 py-1.5">#{h.id}</td>
                  <td className="px-2 py-1.5 font-semibold text-sky-500">{h.bond_identifier || 'INLINE'}</td>
                  <td className="px-2 py-1.5">{h.calculation_type}</td>
                  <td className="px-2 py-1.5">
                    <Badge variant={h.status === 'SUCCESS' ? 'success' : 'danger'}>{h.status}</Badge>
                  </td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(h.clean_price, 4)}</td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(h.dirty_price, 4)}</td>
                  <td className="px-2 py-1.5 text-right">{fmtPct(h.ytm, 3)}</td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(h.modified_duration, 3)}</td>
                  <td className="px-2 py-1.5 text-right">{fmtNum(h.latency_ms, 2)} ms</td>
                  <td className="px-2 py-1.5 text-[11px] text-slate-500">
                    {new Date(h.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
