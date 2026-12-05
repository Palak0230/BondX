import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Search, Trash2 } from 'lucide-react';
import { bondxApi } from '../services/api';
import { Badge, Button, Card, SectionHeader, inputClassName } from '../components/ui';
import { fmtCurrency, fmtNum, fmtPct } from '../utils/format';
import type { Bond } from '../types/bond';

export function BondExplorerPage({
  onInspectBond,
  userRole = 'QUANT_ANALYST',
}: {
  onInspectBond: (bondId: number) => void;
  userRole?: string;
}) {
  const canWrite = userRole === 'ADMIN' || userRole === 'QUANT_ANALYST';
  const canDelete = userRole === 'ADMIN';
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [currency, setCurrency] = useState('');
  const [bondType, setBondType] = useState('');
  const [sortBy, setSortBy] = useState('id');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [page, setPage] = useState(1);
  const [selectedBond, setSelectedBond] = useState<Bond | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const [newBond, setNewBond] = useState({
    isin: 'SYN-CUSTOM-100',
    bond_name: 'Custom Corporate Note 5.25% 2032',
    issuer_name: 'Custom Financial Corp (Synthetic)',
    currency: 'USD',
    bond_type: 'CORPORATE',
    face_value: 100,
    issue_date: '2026-01-15',
    settlement_date: '2026-12-05',
    maturity_date: '2032-01-15',
    coupon_rate: 0.0525,
    coupon_frequency: 2,
    coupon_type: 'FIXED',
    market_yield: 0.05,
    day_count_convention: '30/360_US',
    business_day_convention: 'MODIFIED_FOLLOWING',
    payment_calendar: 'US_GOVT',
  });

  const { data, isLoading } = useQuery({
    queryKey: ['bonds', search, currency, bondType, sortBy, sortDir, page],
    queryFn: () =>
      bondxApi.listBonds({
        search,
        currency,
        bond_type: bondType,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: 10,
      }),
  });

  const createMutation = useMutation({
    mutationFn: () => bondxApi.createBond(newBond),
    onSuccess: () => {
      setShowCreate(false);
      queryClient.invalidateQueries({ queryKey: ['bonds'] });
      queryClient.invalidateQueries({ queryKey: ['overview'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => bondxApi.deleteBond(id),
    onSuccess: () => {
      setSelectedBond(null);
      queryClient.invalidateQueries({ queryKey: ['bonds'] });
      queryClient.invalidateQueries({ queryKey: ['overview'] });
    },
  });

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir('asc');
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Bond Explorer"
        subtitle="Search, filter, inspect, and manage fixed-income instruments persisted in the BondX repository."
        action={
          canWrite ? (
            <Button onClick={() => setShowCreate((v) => !v)}>
              <Plus className="h-4 w-4" />
              New Bond Instrument
            </Button>
          ) : (
            <Badge variant="warning">Read-Only (Viewer)</Badge>
          )
        }
      />

      {showCreate && (
        <Card>
          <h3 className="mb-3 text-sm font-semibold">Create Bond Instrument</h3>
          <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
            <input
              placeholder="ISIN"
              value={newBond.isin}
              onChange={(e) => setNewBond({ ...newBond, isin: e.target.value })}
              className={inputClassName}
            />
            <input
              placeholder="Bond Name"
              value={newBond.bond_name}
              onChange={(e) => setNewBond({ ...newBond, bond_name: e.target.value })}
              className={inputClassName}
            />
            <input
              placeholder="Issuer Name"
              value={newBond.issuer_name}
              onChange={(e) => setNewBond({ ...newBond, issuer_name: e.target.value })}
              className={inputClassName}
            />
            <input
              type="number"
              step="0.0001"
              placeholder="Coupon Rate"
              value={newBond.coupon_rate}
              onChange={(e) => setNewBond({ ...newBond, coupon_rate: Number(e.target.value) })}
              className={inputClassName}
            />
            <input
              type="number"
              step="0.0001"
              placeholder="Market Yield"
              value={newBond.market_yield}
              onChange={(e) => setNewBond({ ...newBond, market_yield: Number(e.target.value) })}
              className={inputClassName}
            />
            <select
              value={newBond.currency}
              onChange={(e) => {
                const ccy = e.target.value;
                setNewBond({
                  ...newBond,
                  currency: ccy,
                  payment_calendar: ccy === 'INR' ? 'INDIA_INR' : ccy === 'EUR' ? 'TARGET' : 'US_GOVT',
                });
              }}
              className={inputClassName}
            >
              <option value="INR">INR (₹) — Indian Rupee</option>
              <option value="USD">USD ($) — US Dollar</option>
              <option value="EUR">EUR (€) — Euro</option>
            </select>
            <input
              type="date"
              value={newBond.maturity_date}
              onChange={(e) => setNewBond({ ...newBond, maturity_date: e.target.value })}
              className={inputClassName}
            />
          </div>
          {createMutation.isError && (
            <div className="mt-2 text-xs text-rose-500">{(createMutation.error as Error).message}</div>
          )}
          <div className="mt-3 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMutation.mutate()} disabled={createMutation.isPending}>
              {createMutation.isPending ? 'Saving...' : 'Save Bond'}
            </Button>
          </div>
        </Card>
      )}

      <Card>
        <div className="mb-4 flex flex-wrap gap-3">
          <div className="relative min-w-[220px] flex-1">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search ISIN, bond name, or issuer..."
              className={`${inputClassName} pl-8`}
            />
          </div>
          <select
            value={currency}
            onChange={(e) => {
              setCurrency(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">All Currencies</option>
            <option value="USD">USD</option>
            <option value="INR">INR</option>
            <option value="EUR">EUR</option>
          </select>
          <select
            value={bondType}
            onChange={(e) => {
              setBondType(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">All Types</option>
            <option value="GOVERNMENT">GOVERNMENT</option>
            <option value="CORPORATE">CORPORATE</option>
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="cursor-pointer px-3 py-2.5" onClick={() => toggleSort('isin')}>
                  ISIN
                </th>
                <th className="cursor-pointer px-3 py-2.5" onClick={() => toggleSort('bond_name')}>
                  Bond Name
                </th>
                <th className="cursor-pointer px-3 py-2.5" onClick={() => toggleSort('issuer_name')}>
                  Issuer
                </th>
                <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => toggleSort('coupon_rate')}>
                  Coupon
                </th>
                <th className="cursor-pointer px-3 py-2.5" onClick={() => toggleSort('maturity_date')}>
                  Maturity
                </th>
                <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => toggleSort('market_yield')}>
                  Yield
                </th>
                <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => toggleSort('last_clean_price')}>
                  Clean Price
                </th>
                <th className="px-3 py-2.5">CCY / Type</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {isLoading && (
                <tr>
                  <td colSpan={8} className="py-6 text-center text-slate-500">
                    Loading bonds...
                  </td>
                </tr>
              )}
              {data?.items.map((b) => (
                <tr
                  key={b.id}
                  onClick={() => setSelectedBond(b)}
                  className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900"
                >
                  <td className="px-3 py-2.5 font-mono font-medium text-sky-500">{b.isin}</td>
                  <td className="px-3 py-2.5 font-medium text-slate-900 dark:text-slate-100">
                    {b.bond_name}
                  </td>
                  <td className="px-3 py-2.5 text-slate-600 dark:text-slate-400">{b.issuer_name}</td>
                  <td className="px-3 py-2.5 text-right font-mono tabular-nums">{fmtPct(b.coupon_rate, 2)}</td>
                  <td className="px-3 py-2.5 font-mono">{b.maturity_date}</td>
                  <td className="px-3 py-2.5 text-right font-mono tabular-nums">{fmtPct(b.market_yield, 2)}</td>
                  <td className="px-3 py-2.5 text-right font-mono font-semibold tabular-nums">
                    {fmtCurrency(b.last_clean_price, b.currency, 4)}
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="flex items-center gap-1">
                      <Badge variant="neutral">{b.currency}</Badge>
                      <Badge variant="info">{b.bond_type}</Badge>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
          <span>
            Showing page {data?.page || 1} ({data?.total || 0} total bonds)
          </span>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <Button
              variant="secondary"
              disabled={!data || page * 10 >= data.total}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      </Card>

      {selectedBond && (
        <Card>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold">{selectedBond.bond_name}</h3>
              <p className="font-mono text-xs text-slate-500">
                {selectedBond.isin} • {selectedBond.issuer_name}
              </p>
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => onInspectBond(selectedBond.id)}>
                Inspect Cash Flows
              </Button>
              {canDelete && (
                <Button
                  variant="danger"
                  onClick={() => deleteMutation.mutate(selectedBond.id)}
                  disabled={deleteMutation.isPending}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete
                </Button>
              )}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
            <div>
              <span className="text-slate-500">Face / Redemption:</span>{' '}
              <span className="font-mono">{fmtNum(selectedBond.face_value, 2)} / {fmtNum(selectedBond.redemption_value, 2)}</span>
            </div>
            <div>
              <span className="text-slate-500">Day Count:</span>{' '}
              <span className="font-mono">{selectedBond.day_count_convention}</span>
            </div>
            <div>
              <span className="text-slate-500">Calendar / BDC:</span>{' '}
              <span className="font-mono">{selectedBond.payment_calendar} / {selectedBond.business_day_convention}</span>
            </div>
            <div>
              <span className="text-slate-500">Dirty Price:</span>{' '}
              <span className="font-mono font-semibold">{fmtNum(selectedBond.last_dirty_price, 4)}</span>
            </div>
          </div>
          {selectedBond.notes && (
            <p className="mt-2 text-xs text-slate-500">{selectedBond.notes}</p>
          )}
        </Card>
      )}
    </div>
  );
}
