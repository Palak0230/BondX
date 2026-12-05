from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.bond import BondTermSheetInput, CashFlowResponse


class PriceCalculationRequest(BaseModel):
    bond_id: Optional[int] = None
    term_sheet: Optional[BondTermSheetInput] = None
    market_yield: Optional[float] = Field(default=None, gt=-1.0, lt=5.0)
    compounding_frequency: Optional[int] = Field(default=None, ge=1, le=12)
    output_precision: int = Field(default=6, ge=0, le=10)
    persist_history: bool = True

    @model_validator(mode="after")
    def require_bond_or_term_sheet(self):
        if self.bond_id is None and self.term_sheet is None:
            raise ValueError("Provide either 'bond_id' or 'term_sheet'.")
        if self.term_sheet is not None and self.market_yield is None:
            raise ValueError("'market_yield' is required when pricing an inline 'term_sheet'.")
        return self


class PriceCalculationResponse(BaseModel):
    calculation_id: Optional[int] = None
    bond_id: Optional[int] = None
    clean_price: Decimal
    dirty_price: Decimal
    accrued_interest: Decimal
    market_yield: float
    ytm: float
    face_value: Decimal
    coupon_rate: Decimal
    compounding_frequency: int
    valuation_status: str
    macaulay_duration: float
    modified_duration: float
    dollar_duration: float
    dv01: float
    convexity: float
    latency_ms: float
    cashflows: List[CashFlowResponse]
    explanation: Dict[str, Any]


class YTMRequest(BaseModel):
    bond_id: Optional[int] = None
    term_sheet: Optional[BondTermSheetInput] = None
    target_price: float = Field(..., gt=0)
    price_type: Literal["CLEAN", "DIRTY"] = "CLEAN"
    compounding_frequency: Optional[int] = Field(default=None, ge=1, le=12)
    tolerance: float = Field(default=1e-10, gt=0, le=1e-3)
    max_iterations: int = Field(default=200, ge=10, le=1000)

    @model_validator(mode="after")
    def require_source(self):
        if self.bond_id is None and self.term_sheet is None:
            raise ValueError("Provide either 'bond_id' or 'term_sheet'.")
        return self


class YTMResponse(BaseModel):
    ytm: float
    iterations: int
    converged: bool
    pricing_residual: float
    method: str
    target_price: float
    price_type: str
    solved_dirty_price: float
    solved_clean_price: float
    latency_ms: float


class BatchBondInputItem(BaseModel):
    isin: Optional[str] = None
    bond_name: Optional[str] = None
    face_value: float = 100.0
    redemption_value: Optional[float] = None
    issue_date: str
    settlement_date: str
    maturity_date: str
    coupon_rate: float = 0.05
    coupon_frequency: int = 2
    coupon_type: str = "FIXED"
    floating_spread_bps: float = 0.0
    market_yield: float
    day_count_convention: str = "ACT/ACT_ICMA"
    business_day_convention: str = "MODIFIED_FOLLOWING"
    payment_calendar: str = "US_GOVT"
    first_coupon_date: Optional[str] = None
    last_coupon_date: Optional[str] = None
    amortization_type: str = "BULLET"


class BatchPricingRequest(BaseModel):
    records: List[Dict[str, Any]] = Field(..., min_length=1, max_length=25000)
    mode: Literal["optimized", "reference"] = "optimized"
    output_precision: int = Field(default=6, ge=0, le=10)


class BatchPricingItemOutput(BaseModel):
    index: int
    identifier: str
    status: str
    clean_price: Optional[Decimal] = None
    dirty_price: Optional[Decimal] = None
    accrued_interest: Optional[Decimal] = None
    market_yield: Optional[float] = None
    error_message: Optional[str] = None


class BatchPricingResponse(BaseModel):
    total_records: int
    valid_records: int
    invalid_records: int
    successfully_priced: int
    failed_calculations: int
    processing_duration_ms: float
    throughput_bonds_per_sec: float
    engine_mode: str
    results: List[BatchPricingItemOutput]
