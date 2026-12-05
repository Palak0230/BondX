"""
Yield curve representation and interpolation engine.

Supports:
- LINEAR: Piecewise linear interpolation on spot yields.
- LOG_LINEAR_DF: Piecewise linear interpolation on ln(DF(T)), converting back to spot yield.
"""

import math
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import List, Sequence

from app.core.exceptions import InvalidFinancialInputError


class InterpolationMethod(str, Enum):
    LINEAR = "LINEAR"
    LOG_LINEAR_DF = "LOG_LINEAR_DF"


@dataclass(frozen=True)
class CurvePoint:
    tenor_years: float
    tenor_label: str
    yield_rate: float
    discount_factor: float


def normalize_interpolation(method: str | InterpolationMethod) -> InterpolationMethod:
    if isinstance(method, InterpolationMethod):
        return method
    key = method.strip().upper()
    try:
        return InterpolationMethod(key)
    except ValueError as exc:
        raise InvalidFinancialInputError(f"Unsupported yield curve interpolation method: '{method}'.") from exc


def discount_factor_from_yield(yield_rate: float, tenor_years: float) -> float:
    """Continuous-equivalent discount factor exp(-r * T) for smooth log-linear interpolation."""
    return math.exp(-yield_rate * tenor_years)


def interpolate_yield(
    points: Sequence[CurvePoint],
    target_tenor: float,
    method: str | InterpolationMethod = InterpolationMethod.LINEAR,
) -> tuple[float, float]:
    """
    Interpolate (yield_rate, discount_factor) at `target_tenor` years.
    Uses flat extrapolation outside the curve endpoints.
    """
    if not points:
        raise InvalidFinancialInputError("Yield curve must contain at least one point.")
    if target_tenor <= 0.0:
        raise InvalidFinancialInputError("Target tenor must be strictly positive.")

    pts = sorted(points, key=lambda p: p.tenor_years)
    interp = normalize_interpolation(method)

    if target_tenor <= pts[0].tenor_years:
        y = pts[0].yield_rate
        return y, discount_factor_from_yield(y, target_tenor)
    if target_tenor >= pts[-1].tenor_years:
        y = pts[-1].yield_rate
        return y, discount_factor_from_yield(y, target_tenor)

    for left, right in zip(pts[:-1], pts[1:]):
        if left.tenor_years <= target_tenor <= right.tenor_years:
            span = right.tenor_years - left.tenor_years
            if span <= 0.0:
                y = left.yield_rate
                return y, discount_factor_from_yield(y, target_tenor)
            w = (target_tenor - left.tenor_years) / span

            if interp == InterpolationMethod.LINEAR:
                y = left.yield_rate + w * (right.yield_rate - left.yield_rate)
                return y, discount_factor_from_yield(y, target_tenor)

            # LOG_LINEAR_DF
            df_l = max(1e-12, left.discount_factor)
            df_r = max(1e-12, right.discount_factor)
            ln_df = math.log(df_l) + w * (math.log(df_r) - math.log(df_l))
            df = math.exp(ln_df)
            y = -ln_df / target_tenor
            return y, df

    y = pts[-1].yield_rate
    return y, discount_factor_from_yield(y, target_tenor)


def build_interpolated_grid(
    points: Sequence[CurvePoint],
    tenors: Sequence[float],
    method: str | InterpolationMethod = InterpolationMethod.LINEAR,
) -> List[CurvePoint]:
    grid: List[CurvePoint] = []
    for t in tenors:
        y, df = interpolate_yield(points, t, method=method)
        label = f"{int(round(t * 12))}M" if t < 1.0 else (f"{int(t)}Y" if float(t).is_integer() else f"{t:.2f}Y")
        grid.append(CurvePoint(tenor_years=t, tenor_label=label, yield_rate=y, discount_factor=df))
    return grid
