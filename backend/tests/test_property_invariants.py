from datetime import date, timedelta
from decimal import Decimal

from hypothesis import given, settings, strategies as st

from app.engine.calendar import BusinessDayConvention, PaymentCalendar
from app.engine.cashflows import BondTermSheet, generate_cashflow_schedule
from app.engine.day_count import DayCountConvention
from app.engine.pricer import price_bond
from app.engine.ytm_solver import solve_ytm


@settings(max_examples=35, deadline=None)
@given(
    face=st.sampled_from([Decimal("100"), Decimal("1000")]),
    coupon=st.floats(min_value=0.01, max_value=0.12),
    freq=st.sampled_from([1, 2, 4]),
    years=st.integers(min_value=2, max_value=15),
    y1=st.floats(min_value=0.01, max_value=0.07),
    dy=st.floats(min_value=0.002, max_value=0.05),
    offset_days=st.integers(min_value=0, max_value=120),
)
def test_hypothesis_pricing_invariants(face, coupon, freq, years, y1, dy, offset_days):
    issue = date(2026, 1, 15)
    settle = issue + timedelta(days=offset_days)
    maturity = date(2026 + years, 1, 15)

    ts = BondTermSheet(
        face_value=face,
        redemption_value=face,
        issue_date=issue,
        settlement_date=settle,
        maturity_date=maturity,
        coupon_rate=Decimal(f"{coupon:.4f}"),
        coupon_frequency=freq,
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )

    # 1. Principal reconciliation & maturity bound
    sched = generate_cashflow_schedule(ts)
    assert sum(cf.principal_repayment for cf in sched) == face
    assert all(cf.payment_date <= maturity for cf in sched)

    # 2. Monotonicity & Clean/Dirty identity
    p1 = price_bond(ts, y1)
    p2 = price_bond(ts, y1 + dy)
    assert p1.dirty_price > p2.dirty_price
    assert p1.dirty_price == p1.clean_price + p1.accrued_interest

    # 3. Yield recovery
    ytm_res = solve_ytm(ts, float(p1.dirty_price), price_type="DIRTY", tolerance=1e-9)
    assert ytm_res.converged
    assert abs(ytm_res.ytm - y1) < 1e-5
