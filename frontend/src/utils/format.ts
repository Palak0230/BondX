export type DisplayCurrency = 'USD' | 'INR';

// Indicative demo FX rates for display/reporting currency conversion only
export const INDICATIVE_USD_TO_INR = 84.5;
export const INDICATIVE_EUR_TO_USD = 1.08;

export function convertCurrencyAmount(
  amount: number,
  fromCurrency: string,
  toCurrency: DisplayCurrency,
): number {
  const src = fromCurrency.toUpperCase();
  if (src === toCurrency) return amount;
  // Normalize to USD first
  let usd = amount;
  if (src === 'INR') usd = amount / INDICATIVE_USD_TO_INR;
  else if (src === 'EUR') usd = amount * INDICATIVE_EUR_TO_USD;

  return toCurrency === 'INR' ? usd * INDICATIVE_USD_TO_INR : usd;
}

export function fmtNum(val: string | number | null | undefined, decimals = 4): string {
  if (val === null || val === undefined || val === '') return '—';
  const n = typeof val === 'string' ? Number(val) : val;
  if (!Number.isFinite(n)) return '—';
  return n.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function fmtPct(val: string | number | null | undefined, decimals = 3): string {
  if (val === null || val === undefined || val === '') return '—';
  const n = typeof val === 'string' ? Number(val) : val;
  if (!Number.isFinite(n)) return '—';
  return `${(n * 100).toFixed(decimals)}%`;
}

export function fmtCurrency(
  val: string | number | null | undefined,
  currency = 'USD',
  decimals = 2,
): string {
  if (val === null || val === undefined || val === '') return '—';
  const n = typeof val === 'string' ? Number(val) : val;
  if (!Number.isFinite(n)) return '—';
  const ccy = currency.toUpperCase();
  const sym = ccy === 'INR' ? '₹' : ccy === 'EUR' ? '€' : ccy === 'GBP' ? '£' : '$';
  const locale = ccy === 'INR' ? 'en-IN' : 'en-US';
  return `${sym}${n.toLocaleString(locale, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`;
}

export function downloadCsv(
  filename: string,
  headers: string[],
  rows: (string | number | null | undefined)[][],
) {
  const escape = (cell: string | number | null | undefined) => {
    const s = cell === null || cell === undefined ? '' : String(cell);
    return s.includes(',') || s.includes('"') || s.includes('\n') ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const csvContent = [
    headers.map(escape).join(','),
    ...rows.map((r) => r.map(escape).join(',')),
  ].join('\n');

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
