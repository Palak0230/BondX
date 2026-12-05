from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AmortizationEntry(BaseModel):
    period: Optional[int] = Field(default=None, ge=1)
    date: Optional[date] = None
    principal_amount: Optional[Decimal] = Field(default=None, ge=0)
    principal_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)


class BondTermSheetInput(BaseModel):
    face_value: Decimal = Field(default=Decimal("100.0"), gt=0)
    redemption_value: Optional[Decimal] = Field(default=None, gt=0)
    issue_date: date
    settlement_date: date
    maturity_date: date
    coupon_rate: Decimal = Field(default=Decimal("0.05"), ge=0, le=1)
    coupon_frequency: int = Field(default=2, ge=0, le=12)
    coupon_type: str = Field(default="FIXED")
    floating_spread_bps: Decimal = Field(default=Decimal("0.0"), ge=-10000, le=10000)
    benchmark_rate: Decimal = Field(default=Decimal("0.0"), ge=0, le=1)
    benchmark_index: Optional[str] = Field(default=None, max_length=48)
    day_count_convention: str = Field(default="ACT/ACT_ICMA")
    business_day_convention: str = Field(default="MODIFIED_FOLLOWING")
    payment_calendar: str = Field(default="US_GOVT")
    first_coupon_date: Optional[date] = None
    last_coupon_date: Optional[date] = None
    amortization_type: str = Field(default="BULLET")
    amortization_schedule: Optional[List[AmortizationEntry]] = None

    @model_validator(mode="after")
    def validate_dates_and_conventions(self):
        if self.redemption_value is None:
            self.redemption_value = self.face_value
        if self.maturity_date <= self.issue_date:
            raise ValueError("maturity_date must be strictly after issue_date")
        if self.settlement_date < self.issue_date:
            raise ValueError("settlement_date cannot precede issue_date")
        if self.settlement_date >= self.maturity_date:
            raise ValueError("settlement_date must be strictly before maturity_date")
        ct = self.coupon_type.strip().upper()
        if ct == "ZERO_COUPON" and self.coupon_rate != 0:
            raise ValueError("Zero-coupon bonds must have coupon_rate = 0")
        if ct != "ZERO_COUPON" and self.coupon_frequency not in (1, 2, 4, 12):
            raise ValueError("coupon_frequency must be 1, 2, 4, or 12 for coupon-bearing bonds")
        if self.first_coupon_date is not None:
            if not (self.issue_date < self.first_coupon_date <= self.maturity_date):
                raise ValueError("first_coupon_date must lie in (issue_date, maturity_date]")
        if self.last_coupon_date is not None:
            if not (self.issue_date < self.last_coupon_date < self.maturity_date):
                raise ValueError("last_coupon_date must lie in (issue_date, maturity_date)")
        return self


class BondCreate(BondTermSheetInput):
    isin: str = Field(..., min_length=3, max_length=32)
    bond_name: str = Field(..., min_length=2, max_length=200)
    issuer_name: str = Field(..., min_length=2, max_length=160)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    bond_type: str = Field(default="GOVERNMENT", max_length=32)
    market_yield: Decimal = Field(default=Decimal("0.045"), gt=-1, lt=5)
    is_callable: bool = False
    call_price: Optional[Decimal] = Field(default=None, gt=0)
    first_call_date: Optional[date] = None
    is_puttable: bool = False
    put_price: Optional[Decimal] = Field(default=None, gt=0)
    is_synthetic: bool = True
    notes: Optional[str] = None


class BondUpdate(BaseModel):
    bond_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    issuer_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=8)
    bond_type: Optional[str] = Field(default=None, max_length=32)
    market_yield: Optional[Decimal] = Field(default=None, gt=-1, lt=5)
    settlement_date: Optional[date] = None
    coupon_rate: Optional[Decimal] = Field(default=None, ge=0, le=1)
    day_count_convention: Optional[str] = None
    business_day_convention: Optional[str] = None
    payment_calendar: Optional[str] = None
    notes: Optional[str] = None


class CashFlowResponse(BaseModel):
    period_index: int
    payment_date: date
    accrual_start_date: date
    accrual_end_date: date
    accrual_fraction: float
    period_number_t: Optional[float] = None
    coupon_amount: Decimal
    principal_repayment: Decimal
    total_cash_flow: Decimal
    discount_factor: float
    present_value: Decimal
    remaining_principal: Decimal
    is_stub: bool


class BondResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    isin: str
    bond_name: str
    issuer_name: str
    currency: str
    bond_type: str
    face_value: Decimal
    redemption_value: Decimal
    issue_date: date
    settlement_date: date
    maturity_date: date
    coupon_rate: Decimal
    coupon_frequency: int
    coupon_type: str
    floating_spread_bps: Decimal
    benchmark_index: Optional[str] = None
    market_yield: Decimal
    day_count_convention: str
    business_day_convention: str
    payment_calendar: str
    first_coupon_date: Optional[date] = None
    last_coupon_date: Optional[date] = None
    amortization_type: str
    amortization_schedule: Optional[List[Dict[str, Any]]] = None
    is_callable: bool
    call_price: Optional[Decimal] = None
    first_call_date: Optional[date] = None
    is_puttable: bool
    put_price: Optional[Decimal] = None
    is_synthetic: bool
    notes: Optional[str] = None
    last_clean_price: Optional[Decimal] = None
    last_dirty_price: Optional[Decimal] = None
    created_at: datetime
    updated_at: datetime


class BondListResponse(BaseModel):
    items: List[BondResponse]
    total: int
    page: int
    page_size: int
