from datetime import date
from decimal import Decimal
import pytest

from app.core.exceptions import ConvergenceError, InvalidFinancialInputError
from app.engine.calendar import BusinessDayConvention, PaymentCalendar
from app.engine.cashflows import BondTermSheet, CouponType
from app.engine.day_count import DayCountConvention
from app.engine.pricer import price_bond
from app.engine.ytm_solver import solve_ytm


@pytest.mark.parametrize("target_y", [-0.015, 0.0, 0.02, 0.044, 0.06, 0.11, 0.28])
def test_invariant_8_yield_recovery_clean_and_dirty(target_y):
    ts = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 2, 15),
        settlement_date=date(2026, 5, 10),
        maturity_date=date(2034, 2, 15),
        coupon_rate=Decimal("0.055"),
        coupon_frequency=2,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    priced = price_bond(ts, target_y, output_precision=8)
    res_clean = solve_ytm(ts, float(priced.clean_price), price_type="CLEAN", tolerance=1e-10)
    res_dirty = solve_ytm(ts, float(priced.dirty_price), price_type="DIRTY", tolerance=1e-10)

    assert res_clean.converged is True
    assert res_dirty.converged is True
    assert res_clean.ytm == pytest.approx(target_y, abs=1e-7)
    assert res_dirty.ytm == pytest.approx(target_y, abs=1e-7)
    assert abs(res_clean.pricing_residual) < 1e-6


def test_ytm_solver_zero_coupon_and_irregular_stub():
    zcb = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 1, 15),
        settlement_date=date(2026, 6, 15),
        maturity_date=date(2031, 1, 15),
        coupon_rate=Decimal("0"),
        coupon_frequency=0,
        coupon_type=CouponType.ZERO_COUPON,
        day_count_convention=DayCountConvention.ACT_ACT_ISDA,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    p = price_bond(zcb, 0.0625, output_precision=8)
    ytm = solve_ytm(zcb, float(p.clean_price), price_type="CLEAN")
    assert ytm.ytm == pytest.approx(0.0625, abs=1e-7)


def test_ytm_invalid_prices_rejected():
    ts = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 1, 15),
        settlement_date=date(2026, 6, 15),
        maturity_date=date(2030, 1, 15),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=2,
    )
    with pytest.raises(InvalidFinancialInputError):
        solve_ytm(ts, -10.0)
    with pytest.raises(ConvergenceError):
        solve_ytm(ts, 1e50)  # Exceeds maximum bracketed price at y = -m + 1e-4
    with pytest.raises(ConvergenceError):
        solve_ytm(ts, 1e-12)  # Below minimum bracketed price at y = 10.0
