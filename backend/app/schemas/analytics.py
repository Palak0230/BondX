from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.bond import BondTermSheetInput


class RiskAnalyticsRequest(BaseModel):
    bond_id: Optional[int] = None
    term_sheet: Optional[BondTermSheetInput] = None
    market_yield: Optional[float] = Field(default=None, gt=-1.0, lt=5.0)
    compounding_frequency: Optional[int] = Field(default=None, ge=1, le=12)

    @model_validator(mode="after")
    def require_source(self):
        if self.bond_id is None and self.term_sheet is None:
            raise ValueError("Provide either 'bond_id' or 'term_sheet'.")
        if self.term_sheet is not None and self.market_yield is None:
            raise ValueError("'market_yield' is required with inline 'term_sheet'.")
        return self


class RateShockOutput(BaseModel):
    shock_bps: int
    shocked_yield: float
    base_dirty_price: float
    shocked_dirty_price: float
    shocked_clean_price: float
    actual_price_change: float
    actual_pct_change: float
    duration_approx_change: float
    duration_convexity_approx_change: float
    approximation_error: float


class PriceYieldPointOutput(BaseModel):
    yield_rate: float
    yield_bps_delta: int
    clean_price: float
    dirty_price: float


class RiskAnalyticsResponse(BaseModel):
    base_clean_price: float
    base_dirty_price: float
    accrued_interest: float
    market_yield: float
    compounding_frequency: int
    macaulay_duration: float
    modified_duration: float
    dollar_duration: float
    dv01: float
    analytical_dv01: float
    convexity: float
    shock_scenarios: List[RateShockOutput]
    price_yield_curve: List[PriceYieldPointOutput]


class RateShockSimulationRequest(BaseModel):
    bond_id: Optional[int] = None
    term_sheet: Optional[BondTermSheetInput] = None
    base_yield: Optional[float] = Field(default=None, gt=-1.0, lt=5.0)
    shock_bps: int = Field(..., ge=-5000, le=5000)

    @model_validator(mode="after")
    def require_source(self):
        if self.bond_id is None and self.term_sheet is None:
            raise ValueError("Provide either 'bond_id' or 'term_sheet'.")
        return self


class RateShockSimulationResponse(BaseModel):
    bond_id: Optional[int] = None
    base_yield: float
    shock_bps: int
    shocked_yield: float
    before_clean_price: float
    before_dirty_price: float
    after_clean_price: float
    after_dirty_price: float
    price_change: float
    pct_change: float
    before_duration: float
    after_duration: float
    before_convexity: float
    after_convexity: float
    before_dv01: float
    after_dv01: float


class PortfolioHoldingInput(BaseModel):
    bond_id: int
    quantity: float = Field(..., gt=0)


class PortfolioAnalyticsRequest(BaseModel):
    portfolio_name: Optional[str] = "Ad-Hoc Institutional Portfolio"
    save_portfolio: bool = False
    base_currency: str = "USD"
    holdings: List[PortfolioHoldingInput] = Field(..., min_length=1)


class PortfolioHoldingResponse(BaseModel):
    bond_id: int
    isin: str
    bond_name: str
    currency: str
    quantity: float
    clean_price: float
    dirty_price: float
    accrued_interest: float
    market_value: float
    weight: float
    coupon_rate: float
    market_yield: float
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: float


class CashFlowBucketResponse(BaseModel):
    period_label: str
    coupon_total: float
    principal_total: float
    total_cash_flow: float


class PortfolioAnalyticsResponse(BaseModel):
    portfolio_id: Optional[int] = None
    portfolio_name: str
    total_market_value: float
    total_clean_value: float
    total_accrued_interest: float
    weighted_average_coupon: float
    weighted_average_yield: float
    portfolio_macaulay_duration: float
    portfolio_modified_duration: float
    portfolio_convexity: float
    portfolio_dv01: float
    holdings: List[PortfolioHoldingResponse]
    cashflow_distribution: List[CashFlowBucketResponse]


class YieldCurvePointInput(BaseModel):
    tenor_years: float = Field(..., gt=0, le=100)
    tenor_label: str = Field(..., min_length=1, max_length=16)
    yield_rate: float = Field(..., gt=-0.5, lt=2.0)


class YieldCurveCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    curve_date: date
    interpolation_method: str = Field(default="LINEAR")
    data_source: str = Field(default="User Defined Curve (Simulated)")
    is_synthetic: bool = True
    points: List[YieldCurvePointInput] = Field(..., min_length=2)


class YieldCurvePointResponse(BaseModel):
    tenor_years: float
    tenor_label: str
    yield_rate: float
    discount_factor: float


class YieldCurveResponse(BaseModel):
    id: int
    name: str
    currency: str
    curve_date: date
    interpolation_method: str
    data_source: str
    is_synthetic: bool
    observations: List[YieldCurvePointResponse]
    interpolated_grid: List[YieldCurvePointResponse]


class DemandElasticityRequest(BaseModel):
    base_price: float = Field(..., gt=0)
    base_demand: float = Field(..., ge=0)
    price_change_pct: Optional[float] = Field(default=None, ge=-99.9, le=500.0)
    demand_change_pct: Optional[float] = Field(default=None, ge=-100.0, le=5000.0)
    new_price: Optional[float] = Field(default=None, ge=0)
    new_demand: Optional[float] = Field(default=None, ge=0)
    assumed_elasticity: Optional[float] = Field(default=-1.25, ge=-20.0, le=20.0)
    market_scenario: str = Field(default="Base Liquidity Regime", max_length=120)
    demand_model: str = Field(default="CONSTANT_ELASTICITY")


class DemandCurvePointResponse(BaseModel):
    price: float
    estimated_demand: float
    pct_price_change: float
    pct_demand_change: float
    elasticity_coefficient: Optional[float] = None
    notional_demand_value: float


class DemandElasticityResponse(BaseModel):
    base_price: float
    base_demand: float
    new_price: float
    new_demand: float
    pct_price_change: float
    pct_demand_change: float
    elasticity_coefficient: Optional[float] = None
    classification: str
    market_scenario: str
    demand_model: str
    is_simulated: bool
    disclaimer: str
    demand_curve: List[DemandCurvePointResponse]


class CalculationHistoryItem(BaseModel):
    id: int
    bond_id: Optional[int] = None
    bond_identifier: Optional[str] = None
    calculation_type: str
    clean_price: Optional[float] = None
    dirty_price: Optional[float] = None
    accrued_interest: Optional[float] = None
    ytm: Optional[float] = None
    modified_duration: Optional[float] = None
    convexity: Optional[float] = None
    dv01: Optional[float] = None
    latency_ms: float
    status: str
    error_message: Optional[str] = None
    input_payload: Dict[str, Any]
    created_at: datetime


class BenchmarkResultResponse(BaseModel):
    id: int
    run_name: str
    workload_size: int
    engine_mode: str
    total_time_ms: float
    throughput_bonds_per_sec: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    memory_mb: float
    environment_info: Dict[str, Any]
    created_at: datetime


class OverviewStatsResponse(BaseModel):
    total_bonds: int
    total_calculations: int
    successful_calculations: int
    average_latency_ms: float
    total_portfolio_value: float
    active_yield_curves: int
    recent_calculations: List[CalculationHistoryItem]
    primary_yield_curve: Optional[YieldCurveResponse] = None
