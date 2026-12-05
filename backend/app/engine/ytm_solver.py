"""
Yield-to-Maturity (YTM) numerical solver using Brent's method (scipy.optimize.brentq).
"""

import math
from dataclasses import dataclass
from typing import Literal, Optional

from scipy.optimize import brentq

from app.core.exceptions import ConvergenceError, InvalidFinancialInputError
from app.engine.cashflows import BondTermSheet, generate_cashflow_schedule
from app.engine.pricer import price_bond_raw
from app.utils.decimal_utils import ensure_finite


@dataclass(frozen=True)
class YTMResult:
    ytm: float
    iterations: int
    converged: bool
    pricing_residual: float
    method: str
    target_price: float
    price_type: str
    solved_dirty_price: float
    solved_clean_price: float


def solve_ytm(
    ts: BondTermSheet,
    target_price: float,
    *,
    price_type: Literal["CLEAN", "DIRTY"] = "CLEAN",
    compounding_frequency: Optional[int] = None,
    tolerance: float = 1e-10,
    max_iterations: int = 200,
) -> YTMResult:
    """
    Solve annual nominal Yield-to-Maturity given a clean or dirty bond price.

    Uses Brent's root-finding algorithm with adaptive bracket expansion.
    """
    target = ensure_finite(target_price, "target_price")
    if target <= 0.0:
        raise InvalidFinancialInputError(f"Target bond price must be positive, got {target}.")
    if tolerance <= 0.0:
        raise InvalidFinancialInputError("Solver tolerance must be strictly positive.")
    if max_iterations < 10:
        raise InvalidFinancialInputError("max_iterations must be at least 10.")

    m = compounding_frequency or (ts.coupon_frequency if ts.coupon_frequency in (1, 2, 4, 12) else 2)
    schedule = generate_cashflow_schedule(ts)

    # Compute accrued interest once (independent of yield)
    _, _, accrued, _, _ = price_bond_raw(
        ts,
        market_yield=0.05,
        compounding_frequency=m,
        schedule=schedule,
    )

    target_dirty = target + accrued if price_type.upper() == "CLEAN" else target
    if target_dirty <= 0.0:
        raise InvalidFinancialInputError(
            f"Implied target dirty price ({target_dirty}) must be positive."
        )

    def objective(y: float) -> float:
        dirty, _, _, _, _ = price_bond_raw(
            ts,
            market_yield=y,
            compounding_frequency=m,
            schedule=schedule,
        )
        return dirty - target_dirty

    # Adaptive bracketing within valid domain (-m, +inf)
    low_candidates = [-0.25, -0.50, -0.80, -float(m) + 1e-4]
    high_candidates = [0.25, 0.75, 1.50, 3.00, 10.00]

    bracket_low: Optional[float] = None
    bracket_high: Optional[float] = None

    # Check y=0 first to orient search cleanly
    f_zero = objective(0.0)
    if abs(f_zero) <= tolerance:
        dirty_sol, clean_sol, _, _, _ = price_bond_raw(ts, 0.0, compounding_frequency=m, schedule=schedule)
        return YTMResult(
            ytm=0.0,
            iterations=1,
            converged=True,
            pricing_residual=f_zero,
            method="brentq",
            target_price=target,
            price_type=price_type.upper(),
            solved_dirty_price=dirty_sol,
            solved_clean_price=clean_sol,
        )

    if f_zero > 0:
        # Price at y=0 is higher than target -> YTM > 0
        bracket_low = 0.0
        for hi in high_candidates:
            if objective(hi) <= 0.0:
                bracket_high = hi
                break
    else:
        # Price at y=0 is lower than target -> YTM < 0
        bracket_high = 0.0
        for lo in low_candidates:
            if 1.0 + lo / m > 0.0 and objective(lo) >= 0.0:
                bracket_low = lo
                break

    if bracket_low is None or bracket_high is None:
        raise ConvergenceError(
            f"Unable to bracket a valid YTM root for target {price_type.lower()} price {target}. "
            "Check that price lies within economically achievable bounds."
        )

    try:
        ytm_val, result_obj = brentq(
            objective,
            bracket_low,
            bracket_high,
            xtol=tolerance,
            rtol=tolerance,
            maxiter=max_iterations,
            full_output=True,
        )
    except (ValueError, RuntimeError) as exc:
        raise ConvergenceError(f"Brent YTM solver failed to converge: {exc}") from exc

    if not result_obj.converged or not math.isfinite(ytm_val):
        raise ConvergenceError("Brent YTM solver reached maximum iterations without converging.")

    dirty_sol, clean_sol, _, _, _ = price_bond_raw(
        ts,
        market_yield=float(ytm_val),
        compounding_frequency=m,
        schedule=schedule,
    )
    residual = dirty_sol - target_dirty

    return YTMResult(
        ytm=float(ytm_val),
        iterations=int(result_obj.iterations),
        converged=bool(result_obj.converged),
        pricing_residual=float(residual),
        method="brentq",
        target_price=target,
        price_type=price_type.upper(),
        solved_dirty_price=dirty_sol,
        solved_clean_price=clean_sol,
    )
