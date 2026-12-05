from datetime import date
import pytest

from app.analytics.elasticity import analyze_demand_elasticity
from app.market.curves import CurvePoint, InterpolationMethod, discount_factor_from_yield, interpolate_yield
from app.market.provider import SyntheticMarketDataProvider


def test_yield_curve_interpolation_methods():
    pts = [
        CurvePoint(1.0, "1Y", 0.04, discount_factor_from_yield(0.04, 1.0)),
        CurvePoint(5.0, "5Y", 0.05, discount_factor_from_yield(0.05, 5.0)),
    ]
    y_lin, _ = interpolate_yield(pts, 3.0, InterpolationMethod.LINEAR)
    assert y_lin == pytest.approx(0.045, rel=1e-10)

    y_log, df_log = interpolate_yield(pts, 3.0, InterpolationMethod.LOG_LINEAR_DF)
    assert 0.04 < y_log < 0.05
    assert 0.0 < df_log < 1.0

    # Exact node recovery
    y1, _ = interpolate_yield(pts, 1.0, InterpolationMethod.LOG_LINEAR_DF)
    assert y1 == pytest.approx(0.04, rel=1e-10)


def test_synthetic_market_provider_flags():
    provider = SyntheticMarketDataProvider()
    curves = provider.get_default_curves(date(2026, 12, 1))
    assert len(curves) >= 4
    assert all(c.is_synthetic is True for c in curves)
    assert all("Synthetic" in c.data_source for c in curves)


def test_demand_elasticity_math_and_zero_guards():
    res = analyze_demand_elasticity(
        base_price=100.0,
        base_demand=10000.0,
        price_change_pct=-5.0,
        demand_change_pct=10.0,
    )
    assert res.elasticity_coefficient == pytest.approx(-2.0, rel=1e-10)
    assert res.classification == "ELASTIC"
    assert res.is_simulated is True

    # Zero price change edge case
    zero_dp = analyze_demand_elasticity(
        base_price=100.0,
        base_demand=10000.0,
        price_change_pct=0.0,
        demand_change_pct=5.0,
    )
    assert zero_dp.elasticity_coefficient is None
    assert zero_dp.classification == "UNDEFINED_ZERO_PRICE_CHANGE"

    # Zero base demand edge case
    zero_q0 = analyze_demand_elasticity(
        base_price=100.0,
        base_demand=0.0,
        price_change_pct=-5.0,
        new_demand=500.0,
    )
    assert zero_q0.elasticity_coefficient is None
    assert zero_q0.classification == "UNDEFINED_ZERO_BASE_DEMAND"
