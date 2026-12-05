"""
Deterministic Discounted Cash-Flow (DCF) Bond Pricing Engine.

Implements:
- Clean price, dirty price, and accrued interest (Dirty = Clean + Accrued).
- Regular periodic discounting and exact year-fraction discounting for non-uniform/stub schedules.
- Zero-coupon, fixed-rate, floating-rate, and amortizing bond valuation.
- Configurable output precision (no silent intermediate rounding).
- Transparent audit/explanation trace.
"""

import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional

from app.core.exceptions import InvalidFinancialInputError
from app.engine.cashflows import (
    BondTermSheet,
    CashFlowItem,
    CouponType,
    generate_cashflow_schedule,
)
from app.engine.day_count import normalize_day_count, year_fraction
from app.utils.decimal_utils import ensure_finite, quantize_decimal


@dataclass(frozen=True)
class PricedCashFlow:
    period_index: int
    payment_date: date
    accrual_start_date: date
    accrual_end_date: date
    accrual_fraction: float
    period_number_t: float
    coupon_amount: Decimal
    principal_repayment: Decimal
    total_cash_flow: Decimal
    discount_factor: float
    present_value: Decimal
    remaining_principal: Decimal
    is_stub: bool


@dataclass(frozen=True)
class BondValuationResult:
    clean_price: Decimal
    dirty_price: Decimal
    accrued_interest: Decimal
    raw_clean_price: float
    raw_dirty_price: float
    raw_accrued_interest: float
    market_yield: float
    compounding_frequency: int
    valuation_status: str  # PAR, PREMIUM, DISCOUNT
    cashflows: List[PricedCashFlow]
    explanation: Dict[str, object]


def _compute_time_periods_and_accrued(
    ts: BondTermSheet,
    schedule: List[CashFlowItem],
    compounding_frequency: int,
) -> tuple[List[tuple[CashFlowItem, float]], float]:
    """
    Compute exact compounding period exponents `t` for future cash flows
    and raw accrued interest in currency units.
    """
    dcc = normalize_day_count(ts.day_count_convention)
    freq = ts.coupon_frequency if ts.coupon_frequency in (1, 2, 4, 12) else compounding_frequency

    future_cfs = [cf for cf in schedule if cf.payment_date > ts.settlement_date]
    if not future_cfs:
        raise InvalidFinancialInputError(
            "No future cash flows remain after settlement date."
        )

    # Zero-coupon bond: no accrued interest; discount using exact day-count fraction * m
    if ts.coupon_type == CouponType.ZERO_COUPON or ts.coupon_frequency == 0:
        cf = future_cfs[-1]
        yf = year_fraction(
            ts.settlement_date,
            cf.payment_date,
            dcc,
            frequency=compounding_frequency,
        )
        t_val = compounding_frequency * yf
        return [(cf, t_val)], 0.0

    # Locate active period for accrued interest
    first_cf = future_cfs[0]
    accrued_interest = 0.0
    if ts.settlement_date > first_cf.accrual_start_date:
        accrued_yf = year_fraction(
            first_cf.accrual_start_date,
            ts.settlement_date,
            dcc,
            frequency=freq,
            ref_start=first_cf.ref_start_date,
            ref_end=first_cf.ref_end_date,
        )
        if first_cf.accrual_fraction > 0:
            ratio = min(1.0, max(0.0, accrued_yf / first_cf.accrual_fraction))
            accrued_interest = float(first_cf.coupon_amount) * ratio

    # Compute period exponent t_i for each future cash flow
    result: List[tuple[CashFlowItem, float]] = []
    if first_cf.is_stub:
        rem_yf = year_fraction(
            ts.settlement_date,
            first_cf.payment_date,
            dcc,
            frequency=freq,
            ref_start=first_cf.ref_start_date,
            ref_end=first_cf.ref_end_date,
        )
        t_cur = compounding_frequency * rem_yf
    else:
        if ts.settlement_date <= first_cf.accrual_start_date:
            t_cur = 1.0
        else:
            rem_yf = year_fraction(
                ts.settlement_date,
                first_cf.payment_date,
                dcc,
                frequency=freq,
                ref_start=first_cf.ref_start_date,
                ref_end=first_cf.ref_end_date,
            )
            t_cur = max(0.0, rem_yf / first_cf.accrual_fraction) if first_cf.accrual_fraction > 0 else 1.0

    result.append((first_cf, t_cur))

    for cf in future_cfs[1:]:
        if cf.is_stub:
            t_cur += compounding_frequency * cf.accrual_fraction
        else:
            # When coupon frequency equals compounding frequency, each regular period is exactly 1.0 period
            if freq == compounding_frequency:
                t_cur += 1.0
            else:
                t_cur += compounding_frequency * cf.accrual_fraction
        result.append((cf, t_cur))

    return result, accrued_interest


def price_bond_raw(
    ts: BondTermSheet,
    market_yield: Optional[float] = None,
    *,
    compounding_frequency: Optional[int] = None,
    schedule: Optional[List[CashFlowItem]] = None,
) -> tuple[float, float, float, List[tuple[CashFlowItem, float, float, float]], int]:
    """
    Fast deterministic float64 valuation kernel without intermediate rounding.

    Returns: (dirty_price, clean_price, accrued_interest, [(cf, t, df, pv), ...], m)
    """
    y = ensure_finite(
        float(market_yield) if market_yield is not None else 0.0,
        "market_yield",
    )
    m = compounding_frequency or (ts.coupon_frequency if ts.coupon_frequency in (1, 2, 4, 12) else 2)
    if m <= 0:
        raise InvalidFinancialInputError("Compounding frequency must be positive.")

    if 1.0 + y / m <= 0.0:
        raise InvalidFinancialInputError(
            f"Yield ({y}) implies non-positive discounting base (1 + y/m <= 0) for frequency {m}."
        )

    sched = schedule if schedule is not None else generate_cashflow_schedule(ts)
    cf_times, accrued = _compute_time_periods_and_accrued(ts, sched, m)

    base = 1.0 + y / m
    dirty = 0.0
    priced_items: List[tuple[CashFlowItem, float, float, float]] = []

    for cf, t in cf_times:
        df = math.pow(base, -t)
        pv = float(cf.total_cash_flow) * df
        if not (math.isfinite(df) and math.isfinite(pv)):
            raise InvalidFinancialInputError("Non-finite discount factor or present value encountered.")
        dirty += pv
        priced_items.append((cf, t, df, pv))

    clean = dirty - accrued
    return dirty, clean, accrued, priced_items, m


def price_bond(
    ts: BondTermSheet,
    market_yield: float,
    *,
    output_precision: int = 6,
    compounding_frequency: Optional[int] = None,
) -> BondValuationResult:
    """
    Full bond valuation returning quantized Decimal outputs, raw float values,
    cash-flow PV schedule, and structured calculation explanation.
    """
    dirty, clean, accrued, priced_items, m = price_bond_raw(
        ts,
        market_yield,
        compounding_frequency=compounding_frequency,
    )

    accrued_dec = quantize_decimal(Decimal(str(accrued)), output_precision)
    dirty_dec = quantize_decimal(Decimal(str(dirty)), output_precision)
    # Enforce exact identity: Clean = Dirty - Accrued at output precision
    clean_dec = dirty_dec - accrued_dec

    par_val = ts.redemption_value
    tol = Decimal("0.005") * (par_val / Decimal("100"))
    if abs(clean_dec - par_val) <= tol:
        status = "PAR"
    elif clean_dec > par_val:
        status = "PREMIUM"
    else:
        status = "DISCOUNT"

    priced_cfs = [
        PricedCashFlow(
            period_index=cf.period_index,
            payment_date=cf.payment_date,
            accrual_start_date=cf.accrual_start_date,
            accrual_end_date=cf.accrual_end_date,
            accrual_fraction=cf.accrual_fraction,
            period_number_t=t,
            coupon_amount=quantize_decimal(cf.coupon_amount, output_precision),
            principal_repayment=quantize_decimal(cf.principal_repayment, output_precision),
            total_cash_flow=quantize_decimal(cf.total_cash_flow, output_precision),
            discount_factor=df,
            present_value=quantize_decimal(Decimal(str(pv)), output_precision),
            remaining_principal=quantize_decimal(cf.remaining_principal, output_precision),
            is_stub=cf.is_stub,
        )
        for cf, t, df, pv in priced_items
    ]

    has_stubs = any(cf.is_stub for cf in priced_cfs)
    explanation = {
        "formula": "P_dirty = SUM_{i=1..N} CF_i / (1 + y/m)^{t_i}; P_clean = P_dirty - AccruedInterest",
        "day_count_convention": ts.day_count_convention.value,
        "business_day_convention": ts.business_day_convention.value,
        "payment_calendar": ts.payment_calendar.value,
        "compounding_frequency": m,
        "future_cashflow_count": len(priced_cfs),
        "has_irregular_stub": has_stubs,
        "discounting_mode": (
            "Actual year-fraction weighted compounding (irregular stub adjustment)"
            if has_stubs or ts.coupon_type == CouponType.ZERO_COUPON
            else "Street periodic compounding with day-count fractional first period"
        ),
        "accrued_interest_raw": accrued,
        "dirty_price_raw": dirty,
        "clean_price_raw": clean,
        "output_precision": output_precision,
        "rounding_mode": "ROUND_HALF_UP (applied only at final output)",
    }

    return BondValuationResult(
        clean_price=clean_dec,
        dirty_price=dirty_dec,
        accrued_interest=accrued_dec,
        raw_clean_price=clean,
        raw_dirty_price=dirty,
        raw_accrued_interest=accrued,
        market_yield=float(market_yield),
        compounding_frequency=m,
        valuation_status=status,
        cashflows=priced_cfs,
        explanation=explanation,
    )
