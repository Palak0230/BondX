from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import InvalidFinancialInputError
from app.engine.calendar import BusinessDayConvention, PaymentCalendar
from app.engine.cashflows import (
    AmortizationType,
    BondTermSheet,
    CouponType,
    generate_cashflow_schedule,
)
from app.engine.day_count import DayCountConvention


@pytest.mark.parametrize("freq,expected_count", [(1, 2), (2, 4), (4, 8), (12, 24)])
def test_regular_frequencies_and_principal_reconciliation(freq, expected_count):
    ts = BondTermSheet(
        face_value=Decimal("1000"),
        redemption_value=Decimal("1000"),
        issue_date=date(2026, 1, 15),
        settlement_date=date(2026, 6, 15),
        maturity_date=date(2028, 1, 15),
        coupon_rate=Decimal("0.06"),
        coupon_frequency=freq,
        coupon_type=CouponType.FIXED,
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    sched = generate_cashflow_schedule(ts)
    assert len(sched) == expected_count
    assert sum(cf.principal_repayment for cf in sched) == Decimal("1000")
    assert all(cf.payment_date <= ts.maturity_date for cf in sched)
    assert len({cf.payment_date for cf in sched}) == len(sched)


def test_zero_coupon_no_coupons():
    ts = BondTermSheet(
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
    sched = generate_cashflow_schedule(ts)
    assert len(sched) == 1
    assert sched[0].coupon_amount == Decimal("0")
    assert sched[0].principal_repayment == Decimal("100")


def test_irregular_first_and_last_stub_periods():
    ts = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 3, 20),
        settlement_date=date(2026, 4, 1),
        maturity_date=date(2028, 8, 10),
        first_coupon_date=date(2026, 6, 15),
        last_coupon_date=date(2028, 6, 15),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=2,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    sched = generate_cashflow_schedule(ts)
    assert sched[0].is_stub is True
    assert sched[0].payment_date == date(2026, 6, 15)
    assert sched[-1].is_stub is True
    assert sched[-1].payment_date == date(2028, 8, 10)
    assert sum(cf.principal_repayment for cf in sched) == Decimal("100")


def test_linear_amortization_schedule():
    ts = BondTermSheet(
        face_value=Decimal("1000"),
        redemption_value=Decimal("1000"),
        issue_date=date(2026, 1, 15),
        settlement_date=date(2026, 2, 1),
        maturity_date=date(2028, 1, 15),
        coupon_rate=Decimal("0.06"),
        coupon_frequency=2,
        coupon_type=CouponType.AMORTIZING,
        amortization_type=AmortizationType.LINEAR,
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    sched = generate_cashflow_schedule(ts)
    assert len(sched) == 4
    # Coupons decline as remaining principal amortizes
    assert sched[0].coupon_amount > sched[1].coupon_amount > sched[2].coupon_amount > sched[3].coupon_amount
    assert sum(cf.principal_repayment for cf in sched) == Decimal("1000")
    assert sched[-1].remaining_principal == Decimal("0")


def test_business_day_adjustment_weekend():
    # 2026-08-15 is a Saturday -> MODIFIED_FOLLOWING under US_GOVT moves to Monday 2026-08-17
    ts = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 2, 15),
        settlement_date=date(2026, 3, 1),
        maturity_date=date(2027, 2, 15),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=2,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        business_day_convention=BusinessDayConvention.MODIFIED_FOLLOWING,
        payment_calendar=PaymentCalendar.US_GOVT,
    )
    sched = generate_cashflow_schedule(ts)
    assert sched[0].payment_date == date(2026, 8, 17)


def test_invalid_term_sheet_rejected():
    with pytest.raises(InvalidFinancialInputError):
        generate_cashflow_schedule(
            BondTermSheet(
                face_value=Decimal("-100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 1, 1),
                settlement_date=date(2026, 2, 1),
                maturity_date=date(2028, 1, 1),
                coupon_rate=Decimal("0.05"),
                coupon_frequency=2,
            )
        )
