import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Download, Upload } from 'lucide-react';
import { bondxApi } from '../services/api';
import { Badge, Button, Card, NoticeBanner, SectionHeader, StatCard } from '../components/ui';
import { downloadCsv, fmtNum } from '../utils/format';
import type { BatchPricingResponse } from '../types/bond';

const SAMPLE_CSV = `isin,bond_name,face_value,redemption_value,issue_date,settlement_date,maturity_date,coupon_rate,coupon_frequency,coupon_type,floating_spread_bps,market_yield,day_count_convention,business_day_convention,payment_calendar,first_coupon_date,last_coupon_date,amortization_type
SYN-DEMO-01,US Treasury 4.25% 2036,100,100,2026-02-15,2026-12-05,2036-02-15,0.0425,2,FIXED,0,0.0440,ACT/ACT_ICMA,MODIFIED_FOLLOWING,US_GOVT,,,BULLET
SYN-DEMO-02,Apex Corp 5.60% 2033,1000,1000,2025-09-01,2026-12-05,2033-09-01,0.0560,2,FIXED,0,0.0515,30/360_US,MODIFIED_FOLLOWING,US_GOVT,,,BULLET
SYN-DEMO-03,Zero Coupon STRIPS 2036,100,100,2026-01-15,2026-12-05,2036-01-15,0.0,0,ZERO_COUPON,0,0.0465,ACT/ACT_ISDA,UNADJUSTED,NONE,,,BULLET
SYN-BAD-04,Invalid Negative Face Bond,-100,100,2026-01-15,2026-12-05,2030-01-15,0.05,2,FIXED,0,0.05,30/360_US,UNADJUSTED,NONE,,,BULLET`;

export function BulkPricingPage() {
  const [file, setFile] = useState<File | null>(null);
  const [mode, setMode] = useState<'optimized' | 'reference'>('optimized');
  const [result, setResult] = useState<BatchPricingResponse | null>(null);

  const uploadMutation = useMutation({
    mutationFn: (targetFile: File) => bondxApi.uploadBatchCsv(targetFile, mode),
    onSuccess: (res) => setResult(res),
  });

  const handleRunSample = () => {
    const sampleFile = new File([SAMPLE_CSV], 'sample_bonds_with_isolation_test.csv', { type: 'text/csv' });
    setFile(sampleFile);
    uploadMutation.mutate(sampleFile);
  };

  const handleExport = () => {
    if (!result) return;
    downloadCsv(
      'bondx_batch_results.csv',
      ['Index', 'Identifier', 'Status', 'CleanPrice', 'DirtyPrice', 'AccruedInterest', 'MarketYield', 'Error'],
      result.results.map((r) => [
        r.index,
        r.identifier,
        r.status,
        r.clean_price ?? '',
        r.dirty_price ?? '',
        r.accrued_interest ?? '',
        r.market_yield ?? '',
        r.error_message ?? '',
      ]),
    );
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Bulk CSV Pricing Engine"
        subtitle="Upload CSV files with thousands of bond term sheets. Invalid records are isolated without corrupting valid batches."
        action={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={handleRunSample}>
              Run Built-In Sample CSV (with Error Isolation Test)
            </Button>
            {result && (
              <Button variant="secondary" onClick={handleExport}>
                <Download className="h-3.5 w-3.5" />
                Download Results CSV
              </Button>
            )}
          </div>
        }
      />

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex cursor-pointer items-center gap-2 rounded-md border border-dashed border-slate-400 px-4 py-2 text-xs font-medium hover:border-sky-500 dark:border-slate-700">
              <Upload className="h-4 w-4 text-sky-500" />
              <span>{file ? file.name : 'Choose CSV file...'}</span>
              <input
                type="file"
                accept=".csv,text/csv"
                className="hidden"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
              />
            </label>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as 'optimized' | 'reference')}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="optimized">Optimized Vectorized Engine (NumPy)</option>
              <option value="reference">Reference Scalar Loop</option>
            </select>
          </div>
          <Button
            disabled={!file || uploadMutation.isPending}
            onClick={() => file && uploadMutation.mutate(file)}
          >
            {uploadMutation.isPending ? 'Processing Batch...' : 'Execute Batch Pricing'}
          </Button>
        </div>
        {uploadMutation.isError && (
          <div className="mt-3">
            <NoticeBanner tone="warning" title="Batch Upload Error">
              {(uploadMutation.error as Error).message}
            </NoticeBanner>
          </div>
        )}
      </Card>

      {result && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <StatCard label="Total Records" value={String(result.total_records)} />
            <StatCard label="Valid / Priced" value={String(result.successfully_priced)} tone="emerald" />
            <StatCard label="Invalid / Failed" value={String(result.failed_calculations)} tone="amber" />
            <StatCard label="Duration" value={`${fmtNum(result.processing_duration_ms, 2)} ms`} tone="sky" />
            <StatCard label="Throughput" value={`${fmtNum(result.throughput_bonds_per_sec, 0)} /s`} />
          </div>

          <Card>
            <h3 className="mb-3 text-sm font-semibold">Batch Output ({result.engine_mode} mode)</h3>
            <div className="max-h-96 overflow-auto">
              <table className="w-full text-left font-mono text-xs tabular-nums">
                <thead className="sticky top-0 border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                  <tr>
                    <th className="px-2 py-2">#</th>
                    <th className="px-2 py-2">Identifier</th>
                    <th className="px-2 py-2">Status</th>
                    <th className="px-2 py-2 text-right">Clean Price</th>
                    <th className="px-2 py-2 text-right">Dirty Price</th>
                    <th className="px-2 py-2 text-right">Accrued</th>
                    <th className="px-2 py-2">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {result.results.slice(0, 500).map((r) => (
                    <tr key={r.index}>
                      <td className="px-2 py-1.5">{r.index + 1}</td>
                      <td className="px-2 py-1.5 font-semibold">{r.identifier}</td>
                      <td className="px-2 py-1.5">
                        <Badge variant={r.status === 'SUCCESS' ? 'success' : 'danger'}>{r.status}</Badge>
                      </td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(r.clean_price, 6)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(r.dirty_price, 6)}</td>
                      <td className="px-2 py-1.5 text-right">{fmtNum(r.accrued_interest, 6)}</td>
                      <td className="px-2 py-1.5 text-rose-500">{r.error_message || 'OK'}</td>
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
