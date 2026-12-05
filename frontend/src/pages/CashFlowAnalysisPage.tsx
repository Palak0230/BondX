import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Download } from 'lucide-react';
import { bondxApi } from '../services/api';
import { Badge, Button, Card, SectionHeader } from '../components/ui';
import { downloadCsv, fmtNum } from '../utils/format';

export function CashFlowAnalysisPage() {
  const { bondId: paramBondId } = useParams<{ bondId?: string }>();
  const initialBondId = paramBondId ? Number(paramBondId) : null;

  const { data: bonds } = useQuery({
    queryKey: ['bonds-cf'],
    queryFn: () => bondxApi.listBonds({ page: 1, page_size: 100 }),
  });

  const [bondId, setBondId] = useState<number>(initialBondId || 1);

  useEffect(() => {
    if (initialBondId) setBondId(initialBondId);
    else if (bonds?.items.length && !bonds.items.some((b) => b.id === bondId)) {
      setBondId(bonds.items[0].id);
    }
  }, [initialBondId, bonds, bondId]);

  const { data: cfData, isLoading } = useQuery({
    queryKey: ['bond-cashflows', bondId],
    queryFn: () => bondxApi.getBondCashflows(bondId),
    enabled: Boolean(bondId),
  });

  const chartData = (cfData?.cashflows || []).map((cf) => ({
    date: cf.payment_date,
    coupon: Number(cf.coupon_amount),
    principal: Number(cf.principal_repayment),
    pv: Number(cf.present_value),
  }));

  const exportSchedule = () => {
    if (!cfData) return;
    downloadCsv(
      `bond_${bondId}_cashflows.csv`,
      ['Period', 'PaymentDate', 'AccrualStart', 'AccrualEnd', 'AccrualFraction', 'Coupon', 'Principal', 'TotalCF', 'DiscountFactor', 'PresentValue'],
      cfData.cashflows.map((c) => [
        c.period_index,
        c.payment_date,
        c.accrual_start_date,
        c.accrual_end_date,
        c.accrual_fraction,
        c.coupon_amount,
        c.principal_repayment,
        c.total_cash_flow,
        c.discount_factor,
        c.present_value,
      ]),
    );
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Cash Flow Analysis"
        subtitle="Inspect contractual coupon, amortization, stub accruals, and discounted present values."
        action={
          <div className="flex items-center gap-2">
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
            <Button variant="secondary" onClick={exportSchedule} disabled={!cfData}>
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </Button>
          </div>
        }
      />

      {isLoading && <div className="py-8 text-center text-sm text-slate-500">Generating schedule...</div>}

      {cfData && (
        <>
          <Card>
            <h3 className="mb-3 text-sm font-semibold">Cash Flow & Present Value Profile</h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="coupon" stackId="cf" fill="#0ea5e9" name="Coupon" />
                  <Bar dataKey="principal" stackId="cf" fill="#10b981" name="Principal" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card>
            <h3 className="mb-3 text-sm font-semibold">Full Contractual Schedule</h3>
            <div className="max-h-[420px] overflow-auto">
              <table className="w-full text-left font-mono text-xs tabular-nums">
                <thead className="sticky top-0 border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                  <tr>
                    <th className="px-2 py-2">Period</th>
                    <th className="px-2 py-2">Accrual Window</th>
                    <th className="px-2 py-2">Pay Date</th>
                    <th className="px-2 py-2 text-right">Frac</th>
                    <th className="px-2 py-2 text-right">Coupon</th>
                    <th className="px-2 py-2 text-right">Principal</th>
                    <th className="px-2 py-2 text-right">Rem Notional</th>
                    <th className="px-2 py-2 text-right">DF</th>
                    <th className="px-2 py-2 text-right">PV</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {cfData.cashflows.map((c) => (
                    <tr key={c.period_index}>
                      <td className="px-2 py-1.5">
                        {c.period_index} {c.is_stub && <Badge variant="warning">Stub</Badge>}
                      </td>
                      <td className="px-2 py-1.5">
                        {c.accrual_start_date} → {c.accrual_end_date}
                      </td>
                      <td className="px-2 py-1.5">{c.payment_date}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(c.accrual_fraction, 6)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(c.coupon_amount, 4)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(c.principal_repayment, 4)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(c.remaining_principal, 2)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(c.discount_factor, 6)}</td>
                      <td className="px-2 py-1.5 text-right text-sky-500">{fmtNum(c.present_value, 4)}</td>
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
