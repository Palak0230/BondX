"""
Day-count fraction implementations for fixed-income accrual and discounting.

Conventions supported:
- ACT/ACT_ISDA: Splits interval by calendar year, dividing by 366 in leap years and 365 otherwise.
- ACT/ACT_ICMA: ICMA Rule 251 using reference coupon period and frequency. When explicit
  reference period dates are omitted on standalone calls, a notional regular period of
  (12 // freq) months is constructed and documented.
- ACT/360: Actual days / 360.
- ACT/365F: Actual days / 365 (Fixed).
- 30/360_US: US Bond Basis (NASD) with end-of-February EOM adjustments.
- 30E/360: Eurobond Basis (30E/360 ISDA/ISMA).
"""

import calendar as pycal
from datetime import date
from enum import Enum
from typing import Optional

from app.core.exceptions import DayCountError


class DayCountConvention(str, Enum):
    ACT_ACT_ISDA = "ACT/ACT_ISDA"
    ACT_ACT_ICMA = "ACT/ACT_ICMA"
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    THIRTY_360_US = "30/360_US"
    THIRTY_E_360 = "30E/360"


_ALIASES = {
    "ACT/ACT": DayCountConvention.ACT_ACT_ISDA,
    "ACTUAL/ACTUAL": DayCountConvention.ACT_ACT_ISDA,
    "ACT/ACT ISDA": DayCountConvention.ACT_ACT_ISDA,
    "ACT/ACT_ISDA": DayCountConvention.ACT_ACT_ISDA,
    "ACT/ACT ICMA": DayCountConvention.ACT_ACT_ICMA,
    "ACT/ACT_ICMA": DayCountConvention.ACT_ACT_ICMA,
    "ACT/360": DayCountConvention.ACT_360,
    "ACTUAL/360": DayCountConvention.ACT_360,
    "ACT/365": DayCountConvention.ACT_365F,
    "ACT/365F": DayCountConvention.ACT_365F,
    "ACT/365 FIXED": DayCountConvention.ACT_365F,
    "ACTUAL/365": DayCountConvention.ACT_365F,
    "ACTUAL/365 FIXED": DayCountConvention.ACT_365F,
    "30/360": DayCountConvention.THIRTY_360_US,
    "30/360 US": DayCountConvention.THIRTY_360_US,
    "30/360_US": DayCountConvention.THIRTY_360_US,
    "30U/360": DayCountConvention.THIRTY_360_US,
    "30E/360": DayCountConvention.THIRTY_E_360,
    "30E/360 ISDA": DayCountConvention.THIRTY_E_360,
}


def normalize_day_count(convention: str | DayCountConvention) -> DayCountConvention:
    if isinstance(convention, DayCountConvention):
        return convention
    key = convention.strip().upper()
    if key in _ALIASES:
        return _ALIASES[key]
    raise DayCountError(f"Unsupported day-count convention: '{convention}'.")


def _subtract_months(d: date, months: int) -> date:
    total_months = d.year * 12 + (d.month - 1) - months
    year, month_zero = divmod(total_months, 12)
    month = month_zero + 1
    max_day = pycal.monthrange(year, month)[1]
    return date(year, month, min(d.day, max_day))


def _add_months(d: date, months: int) -> date:
    total_months = d.year * 12 + (d.month - 1) + months
    year, month_zero = divmod(total_months, 12)
    month = month_zero + 1
    max_day = pycal.monthrange(year, month)[1]
    return date(year, month, min(d.day, max_day))


def _act_act_isda(start: date, end: date) -> float:
    total = 0.0
    for year in range(start.year, end.year + 1):
        slice_start = max(start, date(year, 1, 1))
        slice_end = min(end, date(year + 1, 1, 1))
        if slice_end > slice_start:
            denom = 366.0 if pycal.isleap(year) else 365.0
            total += (slice_end - slice_start).days / denom
    return total


def _act_act_icma(
    start: date,
    end: date,
    frequency: int,
    ref_start: Optional[date],
    ref_end: Optional[date],
) -> float:
    if frequency not in (1, 2, 4, 12):
        # Zero-coupon or invalid periodic frequency falls back to annual notional period
        freq = 1
    else:
        freq = frequency
    step_months = 12 // freq

    if ref_start is None or ref_end is None:
        # Construct notional regular reference period anchored at end
        notional_end = end
        notional_start = _subtract_months(notional_end, step_months)
        if start >= notional_start:
            ref_days = (notional_end - notional_start).days
            return (end - start).days / (freq * ref_days)
        # Long interval: decompose into quasi-coupon periods backward from end
        total = 0.0
        cur_end = end
        while cur_end > start:
            cur_start = _subtract_months(cur_end, step_months)
            sub_start = max(start, cur_start)
            ref_days = (cur_end - cur_start).days
            total += (cur_end - sub_start).days / (freq * ref_days)
            cur_end = cur_start
        return total

    if ref_end <= ref_start:
        raise DayCountError("ICMA reference period end date must be after reference start date.")

    ref_days = (ref_end - ref_start).days
    actual_days = (end - start).days
    if actual_days <= ref_days and start >= ref_start and end <= ref_end:
        return actual_days / (freq * ref_days)

    # Irregular long period handling per ICMA Rule 251: split into notional quasi-periods
    total = 0.0
    cur_start = ref_start
    while cur_start < end:
        cur_end = _add_months(cur_start, step_months)
        ov_start = max(start, cur_start)
        ov_end = min(end, cur_end)
        if ov_end > ov_start:
            quasi_days = (cur_end - cur_start).days
            total += (ov_end - ov_start).days / (freq * quasi_days)
        cur_start = cur_end
    return total


def _thirty_360_us(start: date, end: date) -> float:
    d1, m1, y1 = start.day, start.month, start.year
    d2, m2, y2 = end.day, end.month, end.year

    feb_eom_1 = m1 == 2 and d1 == pycal.monthrange(y1, 2)[1]
    feb_eom_2 = m2 == 2 and d2 == pycal.monthrange(y2, 2)[1]

    if feb_eom_1 and feb_eom_2:
        d2 = 30
    if feb_eom_1:
        d1 = 30
    if d2 == 31 and d1 >= 30:
        d2 = 30
    if d1 == 31:
        d1 = 30

    return (360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)) / 360.0


def _thirty_e_360(start: date, end: date) -> float:
    d1 = 30 if start.day == 31 else start.day
    d2 = 30 if end.day == 31 else end.day
    return (360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)) / 360.0


def year_fraction(
    start: date,
    end: date,
    convention: str | DayCountConvention,
    *,
    frequency: int = 2,
    ref_start: Optional[date] = None,
    ref_end: Optional[date] = None,
) -> float:
    """Calculate the exact year fraction between two dates under the chosen convention."""
    if end < start:
        raise DayCountError(f"End date ({end}) cannot precede start date ({start}).")
    if end == start:
        return 0.0

    conv = normalize_day_count(convention)

    if conv == DayCountConvention.ACT_ACT_ISDA:
        return _act_act_isda(start, end)
    if conv == DayCountConvention.ACT_ACT_ICMA:
        return _act_act_icma(start, end, frequency=frequency, ref_start=ref_start, ref_end=ref_end)
    if conv == DayCountConvention.ACT_360:
        return (end - start).days / 360.0
    if conv == DayCountConvention.ACT_365F:
        return (end - start).days / 365.0
    if conv == DayCountConvention.THIRTY_360_US:
        return _thirty_360_us(start, end)
    if conv == DayCountConvention.THIRTY_E_360:
        return _thirty_e_360(start, end)

    raise DayCountError(f"Unhandled day-count convention: {conv}")


def day_count_days(start: date, end: date, convention: str | DayCountConvention) -> int:
    """Return numerator day count between start and end for display/audit purposes."""
    if end < start:
        raise DayCountError(f"End date ({end}) cannot precede start date ({start}).")
    conv = normalize_day_count(convention)
    if conv in (DayCountConvention.THIRTY_360_US, DayCountConvention.THIRTY_E_360):
        return round(year_fraction(start, end, conv) * 360)
    return (end - start).days
