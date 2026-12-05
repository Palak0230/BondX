"""
Portfolio analytics engine with market-value weighting and strict valuation reconciliation.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Sequence

from app.analytics.risk import compute_risk_metrics
from app.core.exceptions import InvalidFinancialInputError
from app.engine.cashflows import BondTermSheet, generate_cashflow_schedule
from app.engine.pricer import price_bond_raw


@dataclass(frozen=True)
class PortfolioInputHolding:
    bond_id: int
    isin: str
    bond_name: str
    currency: str
    term_sheet: BondTermSheet
    market_yield: float
    quantity: float


@dataclass(frozen=True)
class PortfolioHoldingValuation:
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


@dataclass(frozen=True)
class CashFlowBucket:
    period_label: str  # YYYY-MM
    coupon_total: float
    principal_total: float
    total_cash_flow: float


@dataclass(frozen=True)
class PortfolioAnalyticsResult:
    total_market_value: float
    total_clean_value: float
    total_accrued_interest: float
    weighted_average_coupon: float
    weighted_average_yield: float
    portfolio_macaulay_duration: float
    portfolio_modified_duration: float
    portfolio_convexity: float
    portfolio_dv01: float
    holdings: List[PortfolioHoldingValuation]
    cashflow_distribution: List[CashFlowBucket]


def analyze_portfolio(holdings: Sequence[PortfolioInputHolding]) -> PortfolioAnalyticsResult:
    if not holdings:
        raise InvalidFinancialInputError("Portfolio must contain at least one holding.")

    raw_items = []
    total_mv = 0.0
    total_clean_val = 0.0
    total_accrued_val = 0.0
    cf_buckets: Dict[str, List[float]] = defaultdict(lambda: [0.0, 0.0])

    for h in holdings:
        if h.quantity <= 0:
            raise InvalidFinancialInputError(f"Holding quantity for bond '{h.isin}' must be positive.")
        risk = compute_risk_metrics(h.term_sheet, h.market_yield)
        mv = risk.base_dirty_price * h.quantity
        clean_mv = risk.base_clean_price * h.quantity
        accrued_mv = risk.accrued_interest * h.quantity
        holding_dv01 = risk.dv01 * h.quantity

        total_mv += mv
        total_clean_val += clean_mv
        total_accrued_val += accrued_mv

        sched = generate_cashflow_schedule(h.term_sheet)
        for cf in sched:
            if cf.payment_date > h.term_sheet.settlement_date:
                key = cf.payment_date.strftime("%Y-%m")
                cf_buckets[key][0] += float(cf.coupon_amount) * h.quantity
                cf_buckets[key][1] += float(cf.principal_repayment) * h.quantity

        raw_items.append((h, risk, mv, holding_dv01))

    if total_mv <= 0.0:
        raise InvalidFinancialInputError("Total portfolio market value must be positive.")

    valuations: List[PortfolioHoldingValuation] = []
    w_coupon = 0.0
    w_yield = 0.0
    w_mac_dur = 0.0
    w_mod_dur = 0.0
    w_conv = 0.0
    sum_dv01 = 0.0

    for h, risk, mv, holding_dv01 in raw_items:
        weight = mv / total_mv
        c_rate = float(h.term_sheet.coupon_rate)
        w_coupon += weight * c_rate
        w_yield += weight * h.market_yield
        w_mac_dur += weight * risk.macaulay_duration
        w_mod_dur += weight * risk.modified_duration
        w_conv += weight * risk.convexity
        sum_dv01 += holding_dv01

        valuations.append(
            PortfolioHoldingValuation(
                bond_id=h.bond_id,
                isin=h.isin,
                bond_name=h.bond_name,
                currency=h.currency,
                quantity=h.quantity,
                clean_price=risk.base_clean_price,
                dirty_price=risk.base_dirty_price,
                accrued_interest=risk.accrued_interest,
                market_value=mv,
                weight=weight,
                coupon_rate=c_rate,
                market_yield=h.market_yield,
                macaulay_duration=risk.macaulay_duration,
                modified_duration=risk.modified_duration,
                convexity=risk.convexity,
                dv01=holding_dv01,
            )
        )

    distribution = [
        CashFlowBucket(
            period_label=label,
            coupon_total=vals[0],
            principal_total=vals[1],
            total_cash_flow=vals[0] + vals[1],
        )
        for label, vals in sorted(cf_buckets.items())
    ]

    return PortfolioAnalyticsResult(
        total_market_value=total_mv,
        total_clean_value=total_clean_val,
        total_accrued_interest=total_accrued_val,
        weighted_average_coupon=w_coupon,
        weighted_average_yield=w_yield,
        portfolio_macaulay_duration=w_mac_dur,
        portfolio_modified_duration=w_mod_dur,
        portfolio_convexity=w_conv,
        portfolio_dv01=sum_dv01,
        holdings=valuations,
        cashflow_distribution=distribution,
    )
