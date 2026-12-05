import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { bondxApi } from '../services/api';
import {
  Badge,
  Button,
  Card,
  NoticeBanner,
  SectionHeader,
  StatCard,
  inputClassName,
} from '../components/ui';
import { fmtCurrency, fmtNum, fmtPct, type DisplayCurrency } from '../utils/format';
import type { PriceCalculationResponse, YTMResponse } from '../types/bond';

interface PricingFormValues {
  face_value: number;
  redemption_value: number;
  issue_date: string;
  settlement_date: string;
  maturity_date: string;
  coupon_rate: number;
  coupon_frequency: number;
  coupon_type: string;
  floating_spread_bps: number;
  benchmark_rate: number;
  market_yield: number;
  day_count_convention: string;
  business_day_convention: string;
  payment_calendar: string;
  first_coupon_date: string;
  last_coupon_date: string;
  amortization_type: string;
  output_precision: number;
}

export function BondPricingPage({
  defaultPrecision = 6,
  displayCurrency = 'USD',
}: {
  defaultPrecision?: number;
  displayCurrency?: DisplayCurrency;
}) {
  const queryClient = useQueryClient();
  const [result, setResult] = useState<PriceCalculationResponse | null>(null);
  const [ytmResult, setYtmResult] = useState<YTMResponse | null>(null);
  const [targetPrice, setTargetPrice] = useState<string>('98.50');
  const [priceType, setPriceType] = useState<'CLEAN' | 'DIRTY'>('CLEAN');
  const [selectedBondId, setSelectedBondId] = useState<string>('');
  const [instrumentCurrency, setInstrumentCurrency] = useState<'USD' | 'INR' | 'EUR'>(displayCurrency);

  const { data: bondsList } = useQuery({
    queryKey: ['bonds-select'],
    queryFn: () => bondxApi.listBonds({ page: 1, page_size: 100 }),
  });

  const {
    register,
    handleSubmit,
    reset,
    getValues,
    formState: { errors },
  } = useForm<PricingFormValues>({
    defaultValues: {
      face_value: 100,
      redemption_value: 100,
      issue_date: '2026-02-15',
      settlement_date: '2026-12-05',
      maturity_date: '2036-02-15',
      coupon_rate: 0.0425,
      coupon_frequency: 2,
      coupon_type: 'FIXED',
      floating_spread_bps: 0,
      benchmark_rate: 0,
      market_yield: 0.044,
      day_count_convention: 'ACT/ACT_ICMA',
      business_day_convention: 'MODIFIED_FOLLOWING',
      payment_calendar: 'US_GOVT',
      first_coupon_date: '',
      last_coupon_date: '',
      amortization_type: 'BULLET',
      output_precision: defaultPrecision,
    },
  });

  const priceMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => bondxApi.calculatePrice(payload),
    onSuccess: (res) => {
      setResult(res);
      setTargetPrice(String(res.clean_price));
      queryClient.invalidateQueries({ queryKey: ['overview'] });
      queryClient.invalidateQueries({ queryKey: ['history'] });
    },
  });

  const ytmMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => bondxApi.solveYtm(payload),
    onSuccess: (res) => {
      setYtmResult(res);
      queryClient.invalidateQueries({ queryKey: ['overview'] });
      queryClient.invalidateQueries({ queryKey: ['history'] });
    },
  });

  const buildTermSheet = (v: PricingFormValues) => ({
    face_value: Number(v.face_value),
    redemption_value: Number(v.redemption_value),
    issue_date: v.issue_date,
    settlement_date: v.settlement_date,
    maturity_date: v.maturity_date,
    coupon_rate: v.coupon_type === 'ZERO_COUPON' ? 0 : Number(v.coupon_rate),
    coupon_frequency: v.coupon_type === 'ZERO_COUPON' ? 0 : Number(v.coupon_frequency),
    coupon_type: v.coupon_type,
    floating_spread_bps: Number(v.floating_spread_bps || 0),
    benchmark_rate: Number(v.benchmark_rate || 0),
    day_count_convention: v.day_count_convention,
    business_day_convention: v.business_day_convention,
    payment_calendar: v.payment_calendar,
    first_coupon_date: v.first_coupon_date || null,
    last_coupon_date: v.last_coupon_date || null,
    amortization_type: v.amortization_type,
  });

  const onSubmit = (values: PricingFormValues) => {
    setYtmResult(null);
    priceMutation.mutate({
      term_sheet: buildTermSheet(values),
      market_yield: Number(values.market_yield),
      output_precision: Number(values.output_precision),
      persist_history: true,
    });
  };

  const handleSolveYtm = () => {
    const v = getValues();
    ytmMutation.mutate({
      term_sheet: buildTermSheet(v),
      target_price: Number(targetPrice),
      price_type: priceType,
    });
  };

  const loadFromBond = (idStr: string) => {
    setSelectedBondId(idStr);
    const b = bondsList?.items.find((x) => String(x.id) === idStr);
    if (!b) return;
    if (b.currency === 'USD' || b.currency === 'INR' || b.currency === 'EUR') {
      setInstrumentCurrency(b.currency);
    }
    reset({
      face_value: Number(b.face_value),
      redemption_value: Number(b.redemption_value),
      issue_date: b.issue_date,
      settlement_date: b.settlement_date,
      maturity_date: b.maturity_date,
      coupon_rate: Number(b.coupon_rate),
      coupon_frequency: b.coupon_frequency,
      coupon_type: b.coupon_type,
      floating_spread_bps: Number(b.floating_spread_bps),
      benchmark_rate: b.coupon_type === 'FLOATING' ? 0.04 : 0,
      market_yield: Number(b.market_yield),
      day_count_convention: b.day_count_convention,
      business_day_convention: b.business_day_convention,
      payment_calendar: b.payment_calendar,
      first_coupon_date: b.first_coupon_date || '',
      last_coupon_date: b.last_coupon_date || '',
      amortization_type: b.amortization_type,
      output_precision: defaultPrecision,
    });
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Bond Pricing & YTM Workbench"
        subtitle="Full term-sheet DCF valuation, accrued interest, schedule generation, and Brent YTM root-finding."
        action={
          <select
            value={selectedBondId}
            onChange={(e) => loadFromBond(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">Load stored bond preset...</option>
            {bondsList?.items.map((b) => (
              <option key={b.id} value={b.id}>
                {b.isin} — {b.bond_name}
              </option>
            ))}
          </select>
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-900 dark:text-slate-100">
            Bond Term-Sheet Parameters
          </h2>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-3 text-xs">
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Currency
                </label>
                <select
                  value={instrumentCurrency}
                  onChange={(e) => setInstrumentCurrency(e.target.value as 'USD' | 'INR' | 'EUR')}
                  className={inputClassName}
                >
                  <option value="INR">INR (₹)</option>
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Face Value
                </label>
                <input type="number" step="any" {...register('face_value', { required: true })} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Redemption Value
                </label>
                <input type="number" step="any" {...register('redemption_value', { required: true })} className={inputClassName} />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Issue Date
                </label>
                <input type="date" {...register('issue_date', { required: true })} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Settlement
                </label>
                <input type="date" {...register('settlement_date', { required: true })} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Maturity
                </label>
                <input type="date" {...register('maturity_date', { required: true })} className={inputClassName} />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Coupon Rate (dec)
                </label>
                <input type="number" step="0.0001" {...register('coupon_rate')} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Market Yield (dec)
                </label>
                <input type="number" step="0.0001" {...register('market_yield', { required: true })} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Frequency
                </label>
                <select {...register('coupon_frequency', { valueAsNumber: true })} className={inputClassName}>
                  <option value={1}>Annual (1)</option>
                  <option value={2}>Semiannual (2)</option>
                  <option value={4}>Quarterly (4)</option>
                  <option value={12}>Monthly (12)</option>
                  <option value={0}>Zero (0)</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Coupon Type
                </label>
                <select {...register('coupon_type')} className={inputClassName}>
                  <option value="FIXED">FIXED</option>
                  <option value="ZERO_COUPON">ZERO_COUPON</option>
                  <option value="FLOATING">FLOATING</option>
                  <option value="AMORTIZING">AMORTIZING</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Amortization
                </label>
                <select {...register('amortization_type')} className={inputClassName}>
                  <option value="BULLET">BULLET</option>
                  <option value="LINEAR">LINEAR</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Day Count
                </label>
                <select {...register('day_count_convention')} className={inputClassName}>
                  <option value="ACT/ACT_ICMA">ACT/ACT ICMA</option>
                  <option value="ACT/ACT_ISDA">ACT/ACT ISDA</option>
                  <option value="ACT/360">ACT/360</option>
                  <option value="ACT/365F">ACT/365 Fixed</option>
                  <option value="30/360_US">30/360 US</option>
                  <option value="30E/360">30E/360</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Biz Day Rule
                </label>
                <select {...register('business_day_convention')} className={inputClassName}>
                  <option value="MODIFIED_FOLLOWING">Mod Following</option>
                  <option value="FOLLOWING">Following</option>
                  <option value="PRECEDING">Preceding</option>
                  <option value="UNADJUSTED">Unadjusted</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Calendar
                </label>
                <select {...register('payment_calendar')} className={inputClassName}>
                  <option value="US_GOVT">US_GOVT</option>
                  <option value="TARGET">TARGET</option>
                  <option value="INDIA_INR">INDIA_INR</option>
                  <option value="NONE">NONE</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  1st Stub (opt)
                </label>
                <input type="date" {...register('first_coupon_date')} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Last Stub (opt)
                </label>
                <input type="date" {...register('last_coupon_date')} className={inputClassName} />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                  Precision
                </label>
                <input type="number" min={2} max={10} {...register('output_precision', { valueAsNumber: true })} className={inputClassName} />
              </div>
            </div>

            {Object.keys(errors).length > 0 && (
              <div className="text-rose-500">Please verify required numeric and date fields.</div>
            )}
            {priceMutation.isError && (
              <NoticeBanner tone="warning" title="Pricing Error">
                {(priceMutation.error as Error).message}
              </NoticeBanner>
            )}

            <Button type="submit" className="w-full" disabled={priceMutation.isPending}>
              {priceMutation.isPending ? 'Calculating DCF Valuation...' : 'Calculate Bond Price'}
            </Button>
          </form>

          <div className="mt-5 border-t border-slate-200 pt-4 dark:border-slate-800">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Inverse YTM Solver (Brent&apos;s Method)
            </h3>
            <div className="flex gap-2">
              <input
                type="number"
                step="any"
                value={targetPrice}
                onChange={(e) => setTargetPrice(e.target.value)}
                className={inputClassName}
                placeholder="Target price"
              />
              <select
                value={priceType}
                onChange={(e) => setPriceType(e.target.value as 'CLEAN' | 'DIRTY')}
                className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="CLEAN">Clean</option>
                <option value="DIRTY">Dirty</option>
              </select>
              <Button type="button" variant="secondary" onClick={handleSolveYtm} disabled={ytmMutation.isPending}>
                Solve YTM
              </Button>
            </div>
            {ytmMutation.isError && (
              <div className="mt-2 text-xs text-rose-500">{(ytmMutation.error as Error).message}</div>
            )}
            {ytmResult && (
              <div className="mt-3 rounded-md border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-emerald-700 dark:text-emerald-300">
                    Solved YTM: {fmtPct(ytmResult.ytm, 5)}
                  </span>
                  <Badge variant="success">{ytmResult.method} • {ytmResult.iterations} iters</Badge>
                </div>
                <div className="mt-1 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                  Residual: {ytmResult.pricing_residual.toExponential(3)} | Converged: {String(ytmResult.converged)}
                </div>
              </div>
            )}
          </div>
        </Card>

        <div className="space-y-6 lg:col-span-7">
          {!result ? (
            <Card className="flex h-64 items-center justify-center text-sm text-slate-500">
              Submit the term-sheet form to compute clean/dirty price, accrued interest, risk metrics, and full cash-flow schedule.
            </Card>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <StatCard
                  label={`Clean Price (${instrumentCurrency})`}
                  value={fmtCurrency(result.clean_price, instrumentCurrency, 4)}
                  tone="sky"
                />
                <StatCard
                  label={`Dirty Price (${instrumentCurrency})`}
                  value={fmtCurrency(result.dirty_price, instrumentCurrency, 4)}
                  tone="emerald"
                />
                <StatCard
                  label="Accrued Interest"
                  value={fmtCurrency(result.accrued_interest, instrumentCurrency, 4)}
                />
                <StatCard label="Yield (YTM)" value={fmtPct(result.ytm, 3)} subvalue={result.valuation_status} />
                <StatCard
                  label="Modified Duration"
                  value={`${fmtNum(result.modified_duration, 4)} yrs`}
                  subvalue={`Mac: ${fmtNum(result.macaulay_duration, 4)} yrs`}
                />
                <StatCard
                  label="Convexity / DV01"
                  value={fmtNum(result.convexity, 3)}
                  subvalue={`DV01: ${fmtNum(result.dv01, 5)}`}
                  tone="amber"
                />
              </div>

              <Card>
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-sm font-semibold">Calculation Methodology & Audit</h3>
                  <Badge variant="info">{fmtNum(result.latency_ms, 2)} ms</Badge>
                </div>
                <div className="grid grid-cols-1 gap-2 text-xs text-slate-600 dark:text-slate-300 sm:grid-cols-2">
                  <div>
                    <span className="font-medium">Formula:</span>{' '}
                    <code className="font-mono text-[11px]">{String(result.explanation.formula)}</code>
                  </div>
                  <div>
                    <span className="font-medium">Discounting:</span>{' '}
                    {String(result.explanation.discounting_mode)}
                  </div>
                  <div>
                    <span className="font-medium">Day Count / Calendar:</span>{' '}
                    {String(result.explanation.day_count_convention)} / {String(result.explanation.payment_calendar)}
                  </div>
                  <div>
                    <span className="font-medium">Rounding:</span>{' '}
                    {String(result.explanation.rounding_mode)}
                  </div>
                </div>
              </Card>

              <Card>
                <h3 className="mb-3 text-sm font-semibold">
                  Discounted Cash-Flow Schedule ({result.cashflows.length} future periods)
                </h3>
                <div className="max-h-96 overflow-auto">
                  <table className="w-full text-left font-mono text-xs tabular-nums">
                    <thead className="sticky top-0 border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                      <tr>
                        <th className="px-2 py-2">#</th>
                        <th className="px-2 py-2">Pay Date</th>
                        <th className="px-2 py-2">Accrual Frac</th>
                        <th className="px-2 py-2 text-right">Coupon</th>
                        <th className="px-2 py-2 text-right">Principal</th>
                        <th className="px-2 py-2 text-right">Total CF</th>
                        <th className="px-2 py-2 text-right">DF</th>
                        <th className="px-2 py-2 text-right">PV</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {result.cashflows.map((cf) => (
                        <tr key={cf.period_index}>
                          <td className="px-2 py-1.5">
                            {cf.period_index} {cf.is_stub && <Badge variant="warning">Stub</Badge>}
                          </td>
                          <td className="px-2 py-1.5">{cf.payment_date}</td>
                          <td className="px-2 py-1.5">{fmtNum(cf.accrual_fraction, 5)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtNum(cf.coupon_amount, 4)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtNum(cf.principal_repayment, 4)}</td>
                          <td className="px-2 py-1.5 text-right font-semibold">{fmtNum(cf.total_cash_flow, 4)}</td>
                          <td className="px-2 py-1.5 text-right">{fmtNum(cf.discount_factor, 6)}</td>
                          <td className="px-2 py-1.5 text-right text-sky-500">{fmtNum(cf.present_value, 4)}</td>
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
