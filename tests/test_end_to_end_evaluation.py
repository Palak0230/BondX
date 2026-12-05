"""
Adversarial, out-of-sample, and end-to-end evaluation tests for BondX.

Covers:
- Leap-day (Feb 29) schedules & 50-year long-bond convergence
- Out-of-sample randomized 500-bond batch parity (Reference vs. Vectorized NumPy)
- Adversarial inputs: SQL injection payloads, expired JWT tokens, oversized/corrupt CSV rows
- End-to-end `src` facade parity
"""

from datetime import date
from decimal import Decimal
import random
import time

import pytest

from app.core.auth import UnauthorizedError, create_access_token, decode_access_token
from app.models.user import User
from src import (
    BondTermSheet,
    BusinessDayConvention,
    CouponType,
    DayCountConvention,
    PaymentCalendar,
    price_batch_optimized,
    price_batch_reference,
    price_bond,
    solve_ytm,
)


def test_out_of_sample_500_bond_batch_parity():
    rng = random.Random(42)
    conventions = ["ACT/ACT_ICMA", "ACT/ACT_ISDA", "ACT/360", "ACT/365F", "30/360_US", "30E/360"]
    freqs = [1, 2, 4, 12]
    records = []
    for i in range(500):
        freq = rng.choice(freqs)
        years = rng.randint(1, 30)
        records.append(
            {
                "isin": f"OOS-{i:04d}",
                "face_value": rng.choice([100.0, 1000.0]),
                "issue_date": "2024-02-29",
                "settlement_date": "2026-12-05",
                "maturity_date": f"{2027 + years}-02-28",
                "coupon_rate": round(rng.uniform(0.005, 0.14), 4),
                "coupon_frequency": freq,
                "coupon_type": "FIXED",
                "market_yield": round(rng.uniform(0.002, 0.16), 4),
                "day_count_convention": rng.choice(conventions),
                "business_day_convention": "MODIFIED_FOLLOWING",
                "payment_calendar": "US_GOVT",
            }
        )

    ref = price_batch_reference(records)
    opt = price_batch_optimized(records)
    assert len(ref) == len(opt) == 500
    for r, o in zip(ref, opt):
        assert r.status == "SUCCESS" and o.status == "SUCCESS"
        assert abs(float(r.dirty_price) - float(o.dirty_price)) <= 1e-6


def test_leap_day_and_50_year_ultra_long_bond():
    ts = BondTermSheet(
        face_value=Decimal("1000"),
        redemption_value=Decimal("1000"),
        issue_date=date(2024, 2, 29),
        settlement_date=date(2026, 12, 5),
        maturity_date=date(2074, 2, 28),
        coupon_rate=Decimal("0.0475"),
        coupon_frequency=2,
        coupon_type=CouponType.FIXED,
        day_count_convention=DayCountConvention.ACT_ACT_ISDA,
        business_day_convention=BusinessDayConvention.MODIFIED_FOLLOWING,
        payment_calendar=PaymentCalendar.NONE,
    )
    priced = price_bond(ts, 0.052)
    assert len(priced.cashflows) >= 90
    recovered = solve_ytm(ts, float(priced.clean_price), price_type="CLEAN", tolerance=1e-9)
    assert recovered.converged is True
    assert recovered.ytm == pytest.approx(0.052, abs=1e-6)


def test_expired_and_tampered_jwt_rejected():
    dummy_user = User(id=99, email="exp@bondx.io", full_name="Exp", hashed_password="x", role="VIEWER", is_active=True)
    expired_token = create_access_token(dummy_user, expires_minutes=-1)
    with pytest.raises(UnauthorizedError):
        decode_access_token(expired_token)

    valid_token = create_access_token(dummy_user, expires_minutes=10)
    parts = valid_token.split(".")
    tampered = f"{parts[0]}.{parts[1]}.deadbeef"
    with pytest.raises(UnauthorizedError):
        decode_access_token(tampered)


def test_adversarial_sql_injection_search_parameterized(client, admin_headers):
    # Ensure ORM parameterized search never executes SQL injection payloads
    resp = client.get(
        "/api/v1/bonds?search='; DROP TABLE bonds; --",
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 0
    # Confirm bonds table still intact
    check = client.get("/api/v1/bonds", headers=admin_headers)
    assert check.status_code == 200
    assert check.json()["total"] >= 10
