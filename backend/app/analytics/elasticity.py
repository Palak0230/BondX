"""
Price Elasticity of Demand analytical subsystem for fixed-income simulations.

IMPORTANT: Demand curves generated here use explicit assumed elasticity models
and do not represent empirical institutional order-book data.
"""

import math
from dataclasses import dataclass
from typing import List, Optional

from app.core.exceptions import InvalidFinancialInputError
from app.utils.decimal_utils import ensure_finite


@dataclass(frozen=True)
class DemandCurvePoint:
    price: float
    estimated_demand: float
    pct_price_change: float
    pct_demand_change: float
    elasticity_coefficient: Optional[float]
    notional_demand_value: float


@dataclass(frozen=True)
class ElasticityAnalysisResult:
    base_price: float
    base_demand: float
    new_price: float
    new_demand: float
    pct_price_change: float
    pct_demand_change: float
    elasticity_coefficient: Optional[float]
    classification: str
    market_scenario: str
    demand_model: str
    is_simulated: bool
    disclaimer: str
    demand_curve: List[DemandCurvePoint]


def classify_elasticity(elasticity: Optional[float]) -> str:
    if elasticity is None or not math.isfinite(elasticity):
        return "UNDEFINED"
    abs_e = abs(elasticity)
    if abs_e < 1e-9:
        return "PERFECTLY_INELASTIC"
    if abs_e < 1.0 - 1e-6:
        return "INELASTIC"
    if abs(abs_e - 1.0) <= 1e-6:
        return "UNIT_ELASTIC"
    if abs_e < 100.0:
        return "ELASTIC"
    return "HIGHLY_ELASTIC"


def analyze_demand_elasticity(
    *,
    base_price: float,
    base_demand: float,
    price_change_pct: Optional[float] = None,
    demand_change_pct: Optional[float] = None,
    new_price: Optional[float] = None,
    new_demand: Optional[float] = None,
    assumed_elasticity: Optional[float] = None,
    market_scenario: str = "Base Liquidity Regime",
    demand_model: str = "CONSTANT_ELASTICITY",
) -> ElasticityAnalysisResult:
    """
    Compute Price Elasticity of Demand = (% Change in Quantity Demanded) / (% Change in Price)
    and generate an illustrative demand-vs-price simulation schedule.

    Handles zero-price-change and zero-base-demand safely without division-by-zero or NaN.
    """
    p0 = ensure_finite(base_price, "base_price")
    q0 = ensure_finite(base_demand, "base_demand")

    if p0 <= 0.0:
        raise InvalidFinancialInputError("Base bond price must be strictly positive.")
    if q0 < 0.0:
        raise InvalidFinancialInputError("Base demand quantity cannot be negative.")

    # Resolve new_price and pct_price_change
    if new_price is not None:
        p1 = ensure_finite(new_price, "new_price")
        if p1 < 0.0:
            raise InvalidFinancialInputError("New price cannot be negative.")
        dp_pct = ((p1 - p0) / p0) * 100.0
    elif price_change_pct is not None:
        dp_pct = ensure_finite(price_change_pct, "price_change_pct")
        p1 = max(0.0, p0 * (1.0 + dp_pct / 100.0))
    else:
        dp_pct = 0.0
        p1 = p0

    # Resolve new_demand and pct_demand_change
    if new_demand is not None:
        q1 = ensure_finite(new_demand, "new_demand")
        if q1 < 0.0:
            raise InvalidFinancialInputError("New demand quantity cannot be negative.")
        if q0 == 0.0:
            dq_pct = 0.0 if q1 == 0.0 else math.inf
        else:
            dq_pct = ((q1 - q0) / q0) * 100.0
    elif demand_change_pct is not None:
        dq_pct = ensure_finite(demand_change_pct, "demand_change_pct")
        q1 = max(0.0, q0 * (1.0 + dq_pct / 100.0))
    elif assumed_elasticity is not None:
        e_assumed = ensure_finite(assumed_elasticity, "assumed_elasticity")
        dq_pct = e_assumed * dp_pct
        q1 = max(0.0, q0 * (1.0 + dq_pct / 100.0))
    else:
        dq_pct = 0.0
        q1 = q0

    # Safe elasticity calculation
    if q0 == 0.0:
        elasticity: Optional[float] = None
        classification = "UNDEFINED_ZERO_BASE_DEMAND"
    elif abs(dp_pct) < 1e-12:
        elasticity = None
        classification = "UNDEFINED_ZERO_PRICE_CHANGE"
    elif not math.isfinite(dq_pct):
        elasticity = None
        classification = "UNDEFINED"
    else:
        elasticity = dq_pct / dp_pct
        classification = classify_elasticity(elasticity)

    # Elasticity slope to drive the simulated curve
    curve_elasticity = (
        ensure_finite(assumed_elasticity, "assumed_elasticity")
        if assumed_elasticity is not None
        else (elasticity if elasticity is not None else -1.25)
    )

    curve: List[DemandCurvePoint] = []
    model_upper = demand_model.strip().upper()

    for step_pct in range(-15, 16, 3):
        pt_p = p0 * (1.0 + step_pct / 100.0)
        if pt_p <= 0.0:
            continue
        if q0 == 0.0:
            pt_q = 0.0
            pt_dq_pct = 0.0
            pt_e: Optional[float] = None
        else:
            if model_upper == "LINEAR_DEMAND":
                pt_dq_pct = curve_elasticity * step_pct
                pt_q = max(0.0, q0 * (1.0 + pt_dq_pct / 100.0))
            else:
                # Constant-elasticity (isoelastic): Q(P) = Q0 * (P / P0)^E
                pt_q = max(0.0, q0 * math.pow(pt_p / p0, curve_elasticity))
                pt_dq_pct = ((pt_q - q0) / q0) * 100.0

            pt_e = (pt_dq_pct / step_pct) if step_pct != 0 else curve_elasticity

        curve.append(
            DemandCurvePoint(
                price=pt_p,
                estimated_demand=pt_q,
                pct_price_change=float(step_pct),
                pct_demand_change=pt_dq_pct,
                elasticity_coefficient=pt_e,
                notional_demand_value=pt_p * pt_q,
            )
        )

    return ElasticityAnalysisResult(
        base_price=p0,
        base_demand=q0,
        new_price=p1,
        new_demand=q1,
        pct_price_change=dp_pct,
        pct_demand_change=0.0 if not math.isfinite(dq_pct) else dq_pct,
        elasticity_coefficient=elasticity,
        classification=classification,
        market_scenario=market_scenario,
        demand_model=model_upper,
        is_simulated=True,
        disclaimer=(
            "Simulated demand relationship for analytical scenario modeling only. "
            "Does not represent observed institutional investor order flow."
        ),
        demand_curve=curve,
    )
