import type {
  AuthTokenResponse,
  AuthUser,
  BatchPricingResponse,
  BenchmarkResult,
  Bond,
  BondListResponse,
  CalculationHistoryItem,
  DemandElasticityResponse,
  OverviewStats,
  PortfolioAnalyticsResponse,
  PriceCalculationResponse,
  PublicSummary,
  RateShockSimulationResponse,
  RiskAnalyticsResponse,
  UserRole,
  YieldCurve,
  YTMResponse,
} from '../types/bond';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';
const TOKEN_STORAGE_KEY = 'bondx_access_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_STORAGE_KEY, token);
  else localStorage.removeItem(TOKEN_STORAGE_KEY);
}

let onUnauthorizedCallback: (() => void) | null = null;
export function setOnUnauthorized(cb: (() => void) | null) {
  onUnauthorizedCallback = cb;
}

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  const isFormData = init?.body instanceof FormData;
  const token = getStoredToken();
  const headers: Record<string, string> = isFormData
    ? {}
    : { 'Content-Type': 'application/json' };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(url, {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers as Record<string, string> | undefined),
    },
  });

  if (!res.ok) {
    if (res.status === 401 && !path.includes('/auth/login') && !path.includes('/auth/register')) {
      setStoredToken(null);
      if (onUnauthorizedCallback) onUnauthorizedCallback();
    }
    let errMsg = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (Array.isArray(body.details) && body.details.length > 0) {
        const first = body.details[0];
        const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : '';
        errMsg = field ? `${field}: ${first.msg}` : first.msg || body.message || errMsg;
      } else {
        errMsg = body.message || body.detail || errMsg;
      }
    } catch {
      // ignore non-json errors
    }
    throw new Error(errMsg);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const bondxApi = {
  getHealth: () => apiRequest<{ status: string; service: string }>('/health'),
  getReady: () => apiRequest<{ status: string; database: string }>('/ready'),
  getPublicSummary: () => apiRequest<PublicSummary>('/api/v1/public/summary'),

  login: (email: string, password: string) =>
    apiRequest<AuthTokenResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    requested_role: 'VIEWER' | 'QUANT_ANALYST';
  }) =>
    apiRequest<AuthTokenResponse>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getMe: () => apiRequest<AuthUser>('/api/v1/auth/me'),
  listUsers: () => apiRequest<AuthUser[]>('/api/v1/auth/users'),
  updateUserRole: (userId: number, role: UserRole, isActive: boolean) =>
    apiRequest<AuthUser>(`/api/v1/auth/users/${userId}/role`, {
      method: 'PATCH',
      body: JSON.stringify({ role, is_active: isActive }),
    }),

  getOverview: () => apiRequest<OverviewStats>('/api/v1/overview'),

  listBonds: (params: {
    search?: string;
    currency?: string;
    bond_type?: string;
    coupon_type?: string;
    sort_by?: string;
    sort_dir?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return apiRequest<BondListResponse>(`/api/v1/bonds?${qs.toString()}`);
  },

  getBond: (bondId: number) => apiRequest<Bond>(`/api/v1/bonds/${bondId}`),
  getBondCashflows: (bondId: number) =>
    apiRequest<PriceCalculationResponse>(`/api/v1/bonds/${bondId}/cashflows`),

  createBond: (payload: Record<string, unknown>) =>
    apiRequest<Bond>('/api/v1/bonds', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteBond: (bondId: number) =>
    apiRequest<void>(`/api/v1/bonds/${bondId}`, { method: 'DELETE' }),

  calculatePrice: (payload: Record<string, unknown>) =>
    apiRequest<PriceCalculationResponse>('/api/v1/pricing/calculate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  solveYtm: (payload: Record<string, unknown>) =>
    apiRequest<YTMResponse>('/api/v1/pricing/yield', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getRiskAnalytics: (payload: Record<string, unknown>) =>
    apiRequest<RiskAnalyticsResponse>('/api/v1/analytics/duration', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyzePortfolio: (payload: {
    portfolio_name: string;
    save_portfolio: boolean;
    base_currency: string;
    holdings: { bond_id: number; quantity: number }[];
  }) =>
    apiRequest<PortfolioAnalyticsResponse>('/api/v1/analytics/portfolio', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listPortfolios: () =>
    apiRequest<PortfolioAnalyticsResponse[]>('/api/v1/analytics/portfolios'),

  listYieldCurves: (currency?: string, interpolationMethod?: string) => {
    const qs = new URLSearchParams();
    if (currency) qs.set('currency', currency);
    if (interpolationMethod) qs.set('interpolation_method', interpolationMethod);
    return apiRequest<YieldCurve[]>(`/api/v1/market/yield-curves?${qs.toString()}`);
  },

  createYieldCurve: (payload: Record<string, unknown>) =>
    apiRequest<YieldCurve>('/api/v1/market/yield-curves', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  simulateRateShock: (payload: Record<string, unknown>) =>
    apiRequest<RateShockSimulationResponse>('/api/v1/simulation/rate-shock', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  simulateDemandElasticity: (payload: Record<string, unknown>) =>
    apiRequest<DemandElasticityResponse>('/api/v1/simulation/demand-elasticity', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadBatchCsv: (file: File, mode: 'optimized' | 'reference' = 'optimized', precision = 6) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiRequest<BatchPricingResponse>(
      `/api/v1/pricing/batch-csv?mode=${mode}&output_precision=${precision}`,
      { method: 'POST', body: formData },
    );
  },

  runBatchJson: (records: Record<string, unknown>[], mode: 'optimized' | 'reference' = 'optimized') =>
    apiRequest<BatchPricingResponse>('/api/v1/pricing/batch', {
      method: 'POST',
      body: JSON.stringify({ records, mode }),
    }),

  getHistory: (limit = 100, status?: string) => {
    const qs = new URLSearchParams({ limit: String(limit) });
    if (status) qs.set('status', status);
    return apiRequest<CalculationHistoryItem[]>(`/api/v1/history?${qs.toString()}`);
  },

  getBenchmarks: () => apiRequest<BenchmarkResult[]>('/api/v1/benchmarks'),

  runLiveBenchmark: (workloadSize = 1000) =>
    apiRequest<BenchmarkResult[]>(`/api/v1/benchmarks/run?workload_size=${workloadSize}`, {
      method: 'POST',
    }),
};
