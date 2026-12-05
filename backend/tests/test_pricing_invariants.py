from datetime import date
from decimal import Decimal
import math

import pytest

from app.core.exceptions import InvalidFinancialInputError
from app.engine.calendar import BusinessDayConvention, PaymentCalendar
from app.engine.cashflows import BondTermSheet, CouponType
from app.engine.day_count import DayCountConvention
from app.engine.pricer import price_bond
from app.engine.vectorized_pricer import price_batch_optimized, price_batch_reference


def _sample_fixed_bond(settlement: date = date(2026, 1, 15)) -> BondTermSheet:
    return BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 1, 15),
        settlement_date=settlement,
        maturity_date=date(2031, 1, 15),
        coupon_rate=Decimal("0.06"),
        coupon_frequency=2,
        coupon_type=CouponType.FIXED,
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )


def test_invariant_1_determinism():
    ts = _sample_fixed_bond(date(2026, 4, 10))
    r1 = price_bond(ts, 0.0525)
    r2 = price_bond(ts, 0.0525)
    assert r1.clean_price == r2.clean_price
    assert r1.dirty_price == r2.dirty_price
    assert r1.accrued_interest == r2.accrued_interest
    assert [c.present_value for c in r1.cashflows] == [c.present_value for c in r2.cashflows]


def test_invariant_2_price_monotonicity():
    ts = _sample_fixed_bond(date(2026, 4, 10))
    yields = [0.01, 0.03, 0.05, 0.06, 0.08, 0.12]
    prices = [price_bond(ts, y).dirty_price for y in yields]
    for p_hi, p_lo in zip(prices[:-1], prices[1:]):
        assert p_hi > p_lo


def test_invariant_3_coupon_parity():
    # On coupon/issue date, yield == coupon_rate => Clean == Dirty == Face (100.000000)
    ts = _sample_fixed_bond(date(2026, 1, 15))
    res = price_bond(ts, 0.06)
    assert res.accrued_interest == Decimal("0.000000")
    assert res.dirty_price == Decimal("100.000000")
    assert res.clean_price == Decimal("100.000000")
    assert res.valuation_status == "PAR"


def test_invariant_4_dirty_clean_accrued_identity():
    for settle in (date(2026, 1, 15), date(2026, 3, 20), date(2026, 7, 14), date(2026, 11, 2)):
        ts = _sample_fixed_bond(settle)
        res = price_bond(ts, 0.0485)
        assert res.dirty_price == res.clean_price + res.accrued_interest


def test_invariant_5_zero_coupon_valuation():
    ts = BondTermSheet(
        face_value=Decimal("100"),
        redemption_value=Decimal("100"),
        issue_date=date(2026, 1, 15),
        settlement_date=date(2026, 1, 15),
        maturity_date=date(2031, 1, 15),
        coupon_rate=Decimal("0"),
        coupon_frequency=0,
        coupon_type=CouponType.ZERO_COUPON,
        day_count_convention=DayCountConvention.THIRTY_360_US,
        business_day_convention=BusinessDayConvention.UNADJUSTED,
        payment_calendar=PaymentCalendar.NONE,
    )
    res = price_bond(ts, 0.05, compounding_frequency=2)
    expected = 100.0 / math.pow(1.0 + 0.05 / 2.0, 10.0)
    assert res.accrued_interest == Decimal("0.000000")
    assert float(res.clean_price) == pytest.approx(expected, abs=1e-6)
    assert res.clean_price == res.dirty_price


def test_invariant_9_numerical_validity():
    ts = _sample_fixed_bond()
    with pytest.raises(InvalidFinancialInputError):
        price_bond(ts, float("nan"))
    with pytest.raises(InvalidFinancialInputError):
        price_bond(ts, float("inf"))
    with pytest.raises(InvalidFinancialInputError):
        price_bond(ts, -2.5)  # 1 + (-2.5)/2 <= 0


def test_reference_and_optimized_batch_parity_and_isolation():
    records = [
        {
            "isin": "B-1",
            "face_value": 100,
            "issue_date": "2026-01-15",
            "settlement_date": "2026-06-01",
            "maturity_date": "2031-01-15",
            "coupon_rate": 0.05,
            "coupon_frequency": 2,
            "market_yield": 0.045,
        },
        {
            "isin": "B-BAD",
            "face_value": -100,
            "issue_date": "2026-01-15",
            "settlement_date": "2026-06-01",
            "maturity_date": "2031-01-15",
            "coupon_rate": 0.05,
            "coupon_frequency": 2,
            "market_yield": 0.045,
        },
        {
            "isin": "B-2",
            "face_value": 1000,
            "issue_date": "2026-01-15",
            "settlement_date": "2026-06-01",
            "maturity_date": "2036-01-15",
            "coupon_rate": 0.062,
            "coupon_frequency": 4,
            "market_yield": 0.058,
        },
    ]
    ref = price_batch_reference(records)
    opt = price_batch_optimized(records)

    assert ref[0].status == "SUCCESS" and opt[0].status == "SUCCESS"
    assert ref[1].status == "FAILED" and opt[1].status == "FAILED"
    assert ref[2].status == "SUCCESS" and opt[2].status == "SUCCESS"

    assert abs(float(ref[0].dirty_price) - float(opt[0].dirty_price)) <= 1e-6
    assert abs(float(ref[2].dirty_price) - float(opt[2].dirty_price)) <= 1e-6
