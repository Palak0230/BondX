from datetime import date
import pytest

from app.core.exceptions import DayCountError
from app.engine.day_count import DayCountConvention, year_fraction


def test_act_360_and_act_365f():
    start = date(2026, 1, 1)
    end = date(2026, 7, 1)  # 181 days in non-leap year
    assert year_fraction(start, end, DayCountConvention.ACT_360) == pytest.approx(181 / 360.0, rel=1e-12)
    assert year_fraction(start, end, DayCountConvention.ACT_365F) == pytest.approx(181 / 365.0, rel=1e-12)


def test_act_act_isda_leap_year_split():
    # 2024 is leap (366), 2025 is non-leap (365)
    start = date(2024, 7, 1)
    end = date(2025, 7, 1)
    # Days in 2024: Jul 1 to Jan 1 = 184 days / 366
    # Days in 2025: Jan 1 to Jul 1 = 181 days / 365
    expected = (184 / 366.0) + (181 / 365.0)
    assert year_fraction(start, end, "ACT/ACT_ISDA") == pytest.approx(expected, rel=1e-12)
    # Full leap year
    assert year_fraction(date(2024, 1, 1), date(2025, 1, 1), "ACT/ACT ISDA") == pytest.approx(1.0, rel=1e-12)


def test_act_act_icma_regular_and_stub():
    # Regular semiannual period: always exact 1 / 2 = 0.5
    p_start = date(2026, 2, 15)
    p_end = date(2026, 8, 15)
    assert year_fraction(
        p_start, p_end, DayCountConvention.ACT_ACT_ICMA, frequency=2, ref_start=p_start, ref_end=p_end
    ) == pytest.approx(0.5, rel=1e-12)

    # Accrued 90 days out of 181-day semiannual period
    settle = date(2026, 5, 16)
    expected = 90.0 / (2.0 * 181.0)
    assert year_fraction(
        p_start, settle, DayCountConvention.ACT_ACT_ICMA, frequency=2, ref_start=p_start, ref_end=p_end
    ) == pytest.approx(expected, rel=1e-12)


def test_thirty_360_us_and_eurobond_differences():
    # 2026-01-31 to 2026-03-31
    s = date(2026, 1, 31)
    e = date(2026, 3, 31)
    # 30/360 US: d1=30, d2=30 -> 60/360
    assert year_fraction(s, e, DayCountConvention.THIRTY_360_US) == pytest.approx(60 / 360.0, rel=1e-12)
    # 2026-01-30 to 2026-03-31:
    # US: d1=30, d2=30 -> 60/360; 30E/360: d1=30, d2=30 -> 60/360
    # 2026-01-15 to 2026-03-31:
    # US: d1=15, d2=31 (d1 < 30 so d2 stays 31!) -> (60 + 16)/360 = 76/360
    # 30E: d1=15, d2=30 -> (60 + 15)/360 = 75/360
    s2 = date(2026, 1, 15)
    assert year_fraction(s2, e, DayCountConvention.THIRTY_360_US) == pytest.approx(76 / 360.0, rel=1e-12)
    assert year_fraction(s2, e, DayCountConvention.THIRTY_E_360) == pytest.approx(75 / 360.0, rel=1e-12)


def test_thirty_360_us_feb_eom_rule():
    # Feb 28 (non-leap) to Mar 31 under US Bond Basis: Feb EOM becomes 30, so d2 becomes 30 -> 30/360
    assert year_fraction(date(2025, 2, 28), date(2025, 3, 31), "30/360_US") == pytest.approx(30 / 360.0, rel=1e-12)
    # Same dates under 30E/360: d1=28, d2=30 -> 32/360
    assert year_fraction(date(2025, 2, 28), date(2025, 3, 31), "30E/360") == pytest.approx(32 / 360.0, rel=1e-12)


def test_day_count_validation_errors():
    with pytest.raises(DayCountError):
        year_fraction(date(2026, 5, 1), date(2026, 1, 1), "ACT/365F")
    with pytest.raises(DayCountError):
        year_fraction(date(2026, 1, 1), date(2026, 6, 1), "BOGUS_DCC")
    assert year_fraction(date(2026, 1, 1), date(2026, 1, 1), "ACT/360") == 0.0
