"""
BondX Public Source Entrypoint Facade (`src/`).

Exposes the core deterministic fixed-income quantitative engine modules for direct
Python evaluation and standard `src/` repository structure compliance.
"""

from pathlib import Path
import sys

_BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.analytics.elasticity import analyze_demand_elasticity  # noqa: E402
from app.analytics.portfolio import PortfolioInputHolding, analyze_portfolio  # noqa: E402
from app.analytics.risk import compute_risk_metrics  # noqa: E402
from app.engine.calendar import BusinessDayConvention, PaymentCalendar  # noqa: E402
from app.engine.cashflows import (  # noqa: E402
    AmortizationType,
    BondTermSheet,
    CouponType,
    generate_cashflow_schedule,
)
from app.engine.day_count import DayCountConvention, year_fraction  # noqa: E402
from app.engine.pricer import price_bond, price_bond_raw  # noqa: E402
from app.engine.vectorized_pricer import price_batch_optimized, price_batch_reference  # noqa: E402
from app.engine.ytm_solver import solve_ytm  # noqa: E402
from app.market.curves import InterpolationMethod, interpolate_yield  # noqa: E402
from app.market.provider import SyntheticMarketDataProvider  # noqa: E402

__all__ = [
    "AmortizationType",
    "BondTermSheet",
    "BusinessDayConvention",
    "CouponType",
    "DayCountConvention",
    "InterpolationMethod",
    "PaymentCalendar",
    "PortfolioInputHolding",
    "SyntheticMarketDataProvider",
    "analyze_demand_elasticity",
    "analyze_portfolio",
    "compute_risk_metrics",
    "generate_cashflow_schedule",
    "interpolate_yield",
    "price_batch_optimized",
    "price_batch_reference",
    "price_bond",
    "price_bond_raw",
    "solve_ytm",
    "year_fraction",
]
