from datetime import date
from decimal import Decimal
import pytest

from app.analytics.risk import compute_risk_metrics
from app.engine.calendar import BusinessDayConvention, PaymentCalendar
from app.engine.cashflows import BondTermSheet, CouponType
from app.engine.day_count import DayCountConvention


def test_duration_convexity_dv01_and_shocks():
    ts = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 1, 15),
        settlement_date=date(2026, 1, 15),
        maturity_date=date(2036, 1, 15),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=2,
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    risk = compute_risk_metrics(ts, 0.05)

    assert 0 < risk.macaulay_duration < 10.0
    assert risk.modified_duration == pytest.approx(risk.macaulay_duration / 1.025, rel=1e-10)
    assert risk.convexity > 0.0
    assert risk.dv01 == pytest.approx(risk.analytical_dv01, rel=1e-4)
    assert len(risk.shock_scenarios) == 8

    # Duration + Convexity second-order Taylor error should be much smaller than Duration-only error at +/-200bps
    for s in risk.shock_scenarios:
        if abs(s.shock_bps) == 200:
            dur_err = abs(s.actual_price_change - s.duration_approx_change)
            conv_err = abs(s.approximation_error)
            assert conv_err < dur_err


def test_zero_coupon_macaulay_duration_equals_maturity():
    ts = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 1, 15),
        settlement_date=date(2026, 1, 15),
        maturity_date=date(2033, 1, 15),
        coupon_rate=Decimal("0"),
        coupon_frequency=0,
        coupon_type=CouponType.ZERO_COUPON,
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    risk = compute_risk_metrics(ts, 0.045, compounding_frequency=2)
    assert risk.macaulay_duration == pytest.approx(7.0, abs=1e-9)
