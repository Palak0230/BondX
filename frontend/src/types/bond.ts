export type UserRole = 'ADMIN' | 'QUANT_ANALYST' | 'VIEWER';

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  permissions: string[];
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface PublicSummary {
  total_bonds: number;
  portfolio_value: number;
  benchmark_clean_price: number;
  benchmark_ytm: number;
  benchmark_mod_duration: number;
}

export type NavSection =
  | 'overview'
  | 'pricing'
  | 'explorer'
  | 'portfolio'
  | 'cashflows'
  | 'yield-curve'
  | 'risk'
  | 'market-sim'
  | 'elasticity'
  | 'bulk-pricing'
  | 'benchmarks'
  | 'history'
  | 'settings';

export interface Bond {
  id: number;
  isin: string;
  bond_name: string;
  issuer_name: string;
  currency: string;
  bond_type: string;
  face_value: string | number;
  redemption_value: string | number;
  issue_date: string;
  settlement_date: string;
  maturity_date: string;
  coupon_rate: string | number;
  coupon_frequency: number;
  coupon_type: string;
  floating_spread_bps: string | number;
  benchmark_index?: string | null;
  market_yield: string | number;
  day_count_convention: string;
  business_day_convention: string;
  payment_calendar: string;
  first_coupon_date?: string | null;
  last_coupon_date?: string | null;
  amortization_type: string;
  is_callable: boolean;
  is_puttable: boolean;
  is_synthetic: boolean;
  notes?: string | null;
  last_clean_price?: string | number | null;
  last_dirty_price?: string | number | null;
  created_at: string;
  updated_at: string;
}

export interface BondListResponse {
  items: Bond[];
  total: number;
  page: number;
  page_size: number;
}

export interface CashFlowItem {
  period_index: number;
  payment_date: string;
  accrual_start_date: string;
  accrual_end_date: string;
  accrual_fraction: number;
  period_number_t?: number | null;
  coupon_amount: string | number;
  principal_repayment: string | number;
  total_cash_flow: string | number;
  discount_factor: number;
  present_value: string | number;
  remaining_principal: string | number;
  is_stub: boolean;
}

export interface PriceCalculationResponse {
  calculation_id?: number | null;
  bond_id?: number | null;
  clean_price: string | number;
  dirty_price: string | number;
  accrued_interest: string | number;
  market_yield: number;
  ytm: number;
  face_value: string | number;
  coupon_rate: string | number;
  compounding_frequency: number;
  valuation_status: string;
  macaulay_duration: number;
  modified_duration: number;
  dollar_duration: number;
  dv01: number;
  convexity: number;
  latency_ms: number;
  cashflows: CashFlowItem[];
  explanation: Record<string, unknown>;
}

export interface YTMResponse {
  ytm: number;
  iterations: number;
  converged: boolean;
  pricing_residual: number;
  method: string;
  target_price: number;
  price_type: string;
  solved_dirty_price: number;
  solved_clean_price: number;
  latency_ms: number;
}

export interface RateShockItem {
  shock_bps: number;
  shocked_yield: number;
  base_dirty_price: number;
  shocked_dirty_price: number;
  shocked_clean_price: number;
  actual_price_change: number;
  actual_pct_change: number;
  duration_approx_change: number;
  duration_convexity_approx_change: number;
  approximation_error: number;
}

export interface RiskAnalyticsResponse {
  base_clean_price: number;
  base_dirty_price: number;
  accrued_interest: number;
  market_yield: number;
  compounding_frequency: number;
  macaulay_duration: number;
  modified_duration: number;
  dollar_duration: number;
  dv01: number;
  analytical_dv01: number;
  convexity: number;
  shock_scenarios: RateShockItem[];
  price_yield_curve: {
    yield_rate: number;
    yield_bps_delta: number;
    clean_price: number;
    dirty_price: number;
  }[];
}

export interface YieldCurvePoint {
  tenor_years: number;
  tenor_label: string;
  yield_rate: number;
  discount_factor: number;
}

export interface YieldCurve {
  id: number;
  name: string;
  currency: string;
  curve_date: string;
  interpolation_method: string;
  data_source: string;
  is_synthetic: boolean;
  observations: YieldCurvePoint[];
  interpolated_grid: YieldCurvePoint[];
}

export interface PortfolioHoldingResult {
  bond_id: number;
  isin: string;
  bond_name: string;
  currency: string;
  quantity: number;
  clean_price: number;
  dirty_price: number;
  accrued_interest: number;
  market_value: number;
  weight: number;
  coupon_rate: number;
  market_yield: number;
  macaulay_duration: number;
  modified_duration: number;
  convexity: number;
  dv01: number;
}

export interface PortfolioAnalyticsResponse {
  portfolio_id?: number | null;
  portfolio_name: string;
  total_market_value: number;
  total_clean_value: number;
  total_accrued_interest: number;
  weighted_average_coupon: number;
  weighted_average_yield: number;
  portfolio_macaulay_duration: number;
  portfolio_modified_duration: number;
  portfolio_convexity: number;
  portfolio_dv01: number;
  holdings: PortfolioHoldingResult[];
  cashflow_distribution: {
    period_label: string;
    coupon_total: number;
    principal_total: number;
    total_cash_flow: number;
  }[];
}

export interface RateShockSimulationResponse {
  bond_id?: number | null;
  base_yield: number;
  shock_bps: number;
  shocked_yield: number;
  before_clean_price: number;
  before_dirty_price: number;
  after_clean_price: number;
  after_dirty_price: number;
  price_change: number;
  pct_change: number;
  before_duration: number;
  after_duration: number;
  before_convexity: number;
  after_convexity: number;
  before_dv01: number;
  after_dv01: number;
}

export interface DemandElasticityResponse {
  base_price: number;
  base_demand: number;
  new_price: number;
  new_demand: number;
  pct_price_change: number;
  pct_demand_change: number;
  elasticity_coefficient?: number | null;
  classification: string;
  market_scenario: string;
  demand_model: string;
  is_simulated: boolean;
  disclaimer: string;
  demand_curve: {
    price: number;
    estimated_demand: number;
    pct_price_change: number;
    pct_demand_change: number;
    elasticity_coefficient?: number | null;
    notional_demand_value: number;
  }[];
}

export interface BatchPricingItemOutput {
  index: number;
  identifier: string;
  status: string;
  clean_price?: string | number | null;
  dirty_price?: string | number | null;
  accrued_interest?: string | number | null;
  market_yield?: number | null;
  error_message?: string | null;
}

export interface BatchPricingResponse {
  total_records: number;
  valid_records: number;
  invalid_records: number;
  successfully_priced: number;
  failed_calculations: number;
  processing_duration_ms: number;
  throughput_bonds_per_sec: number;
  engine_mode: string;
  results: BatchPricingItemOutput[];
}

export interface CalculationHistoryItem {
  id: number;
  bond_id?: number | null;
  bond_identifier?: string | null;
  calculation_type: string;
  clean_price?: number | null;
  dirty_price?: number | null;
  accrued_interest?: number | null;
  ytm?: number | null;
  modified_duration?: number | null;
  convexity?: number | null;
  dv01?: number | null;
  latency_ms: number;
  status: string;
  error_message?: string | null;
  input_payload: Record<string, unknown>;
  created_at: string;
}

export interface BenchmarkResult {
  id: number;
  run_name: string;
  workload_size: number;
  engine_mode: string;
  total_time_ms: number;
  throughput_bonds_per_sec: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  memory_mb: number;
  environment_info: Record<string, unknown>;
  created_at: string;
}

export interface OverviewStats {
  total_bonds: number;
  total_calculations: number;
  successful_calculations: number;
  average_latency_ms: number;
  total_portfolio_value: number;
  active_yield_curves: number;
  recent_calculations: CalculationHistoryItem[];
  primary_yield_curve?: YieldCurve | null;
}
