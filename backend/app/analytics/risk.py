"""
Interest-rate risk analytics: Macaulay Duration, Modified Duration, Dollar Duration,
DV01, Convexity, price-yield curve profiles, and standard rate-shock scenarios.
"""

from dataclasses import dataclass
from typing import List, Optional, Sequence

from app.core.exceptions import InvalidFinancialInputError
from app.engine.cashflows import BondTermSheet, generate_cashflow_schedule
from app.engine.pricer import price_bond_raw
from app.utils.decimal_utils import ensure_finite


STANDARD_SHOCK_BPS: tuple[int, ...] = (-200, -100, -50, -25, 25, 50, 100, 200)


@dataclass(frozen=True)
class RateShockResult:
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


@dataclass(frozen=True)
class PriceYieldPoint:
    yield_rate: float
    yield_bps_delta: int
    clean_price: float
    dirty_price: float


@dataclass(frozen=True)
class RiskMetricsResult:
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
    shock_scenarios: List[RateShockResult]
    price_yield_curve: List[PriceYieldPoint]


def compute_risk_metrics(
    ts: BondTermSheet,
    market_yield: float,
    *,
    compounding_frequency: Optional[int] = None,
    shock_bps_list: Sequence[int] = STANDARD_SHOCK_BPS,
) -> RiskMetricsResult:
    """
    Compute exact duration, convexity, DV01, and yield shock scenarios
    consistent with the bond's cash-flow schedule and compounding frequency.
    """
    y = ensure_finite(market_yield, "market_yield")
    schedule = generate_cashflow_schedule(ts)
    dirty, clean, accrued, priced_items, m = price_bond_raw(
        ts,
        y,
        compounding_frequency=compounding_frequency,
        schedule=schedule,
    )

    if dirty <= 0.0:
        raise InvalidFinancialInputError("Dirty price must be positive to compute duration and convexity.")

    base_factor = 1.0 + y / m
    mac_numerator = 0.0
    conv_numerator = 0.0

    for _cf, t, _df, pv in priced_items:
        time_years = t / m
        mac_numerator += time_years * pv
        conv_numerator += pv * t * (t + 1.0)

    mac_duration = mac_numerator / dirty
    mod_duration = mac_duration / base_factor
    dollar_duration = mod_duration * dirty
    analytical_dv01 = dollar_duration * 0.0001
    convexity = conv_numerator / (dirty * (m * m) * (base_factor * base_factor))

    # Central finite-difference DV01 (1 bp = 0.0001)
    bp = 0.0001
    if 1.0 + (y - bp) / m > 0.0:
        p_down, _, _, _, _ = price_bond_raw(ts, y - bp, compounding_frequency=m, schedule=schedule)
        p_up, _, _, _, _ = price_bond_raw(ts, y + bp, compounding_frequency=m, schedule=schedule)
        dv01 = (p_down - p_up) / 2.0
    else:
        dv01 = analytical_dv01

    shocks: List[RateShockResult] = []
    for bps in shock_bps_list:
        dy = bps / 10000.0
        y_shocked = y + dy
        if 1.0 + y_shocked / m <= 0.0:
            continue
        p_dirty_s, p_clean_s, _, _, _ = price_bond_raw(
            ts, y_shocked, compounding_frequency=m, schedule=schedule
        )
        actual_chg = p_dirty_s - dirty
        actual_pct = (actual_chg / dirty) * 100.0
        dur_approx = -mod_duration * dy * dirty
        dur_conv_approx = (-mod_duration * dy + 0.5 * convexity * (dy * dy)) * dirty
        shocks.append(
            RateShockResult(
                shock_bps=bps,
                shocked_yield=y_shocked,
                base_dirty_price=dirty,
                shocked_dirty_price=p_dirty_s,
                shocked_clean_price=p_clean_s,
                actual_price_change=actual_chg,
                actual_pct_change=actual_pct,
                duration_approx_change=dur_approx,
                duration_convexity_approx_change=dur_conv_approx,
                approximation_error=actual_chg - dur_conv_approx,
            )
        )

    # Price-yield curve across [-300, +300] bps in 25 bps increments
    curve_points: List[PriceYieldPoint] = []
    for bps in range(-300, 325, 25):
        y_pt = y + bps / 10000.0
        if 1.0 + y_pt / m <= 1e-4:
            continue
        p_d, p_c, _, _, _ = price_bond_raw(ts, y_pt, compounding_frequency=m, schedule=schedule)
        curve_points.append(
            PriceYieldPoint(
                yield_rate=y_pt,
                yield_bps_delta=bps,
                clean_price=p_c,
                dirty_price=p_d,
            )
        )

    return RiskMetricsResult(
        base_clean_price=clean,
        base_dirty_price=dirty,
        accrued_interest=accrued,
        market_yield=y,
        compounding_frequency=m,
        macaulay_duration=mac_duration,
        modified_duration=mod_duration,
        dollar_duration=dollar_duration,
        dv01=dv01,
        analytical_dv01=analytical_dv01,
        convexity=convexity,
        shock_scenarios=shocks,
        price_yield_curve=curve_points,
    )
