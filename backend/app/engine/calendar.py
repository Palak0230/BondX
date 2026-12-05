"""
Business-day adjustment conventions and payment holiday calendars.

Supported calendars:
- NONE: Calendar days (no weekend/holiday adjustment unless business-day rule applied).
- TARGET: Weekends + New Year's Day, Good Friday, Easter Monday, Labour Day (May 1), Christmas, Boxing Day.
- US_GOVT: Weekends + SIFMA/US Federal fixed/observed holidays.
- INDIA_INR: Weekends + Republic Day (Jan 26), Independence Day (Aug 15), Gandhi Jayanti (Oct 2), Christmas, New Year.
"""

import calendar as pycal
from datetime import date, timedelta
from enum import Enum
from functools import lru_cache

from app.core.exceptions import InvalidFinancialInputError


class BusinessDayConvention(str, Enum):
    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


class PaymentCalendar(str, Enum):
    NONE = "NONE"
    TARGET = "TARGET"
    US_GOVT = "US_GOVT"
    INDIA_INR = "INDIA_INR"


def normalize_business_day_convention(val: str | BusinessDayConvention) -> BusinessDayConvention:
    if isinstance(val, BusinessDayConvention):
        return val
    key = val.strip().upper().replace(" ", "_")
    try:
        return BusinessDayConvention(key)
    except ValueError as exc:
        raise InvalidFinancialInputError(f"Unsupported business-day convention: '{val}'.") from exc


def normalize_payment_calendar(val: str | PaymentCalendar) -> PaymentCalendar:
    if isinstance(val, PaymentCalendar):
        return val
    key = val.strip().upper().replace(" ", "_")
    aliases = {"US": "US_GOVT", "NY": "US_GOVT", "SIFMA": "US_GOVT", "IN": "INDIA_INR", "MUMBAI": "INDIA_INR"}
    key = aliases.get(key, key)
    try:
        return PaymentCalendar(key)
    except ValueError as exc:
        raise InvalidFinancialInputError(f"Unsupported payment calendar: '{val}'.") from exc


def _easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm for Easter Sunday."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _observed_us_holiday(d: date) -> date:
    if d.weekday() == 5:  # Saturday -> Friday
        return d - timedelta(days=1)
    if d.weekday() == 6:  # Sunday -> Monday
        return d + timedelta(days=1)
    return d


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    last_day = date(year, month, pycal.monthrange(year, month)[1])
    offset = (last_day.weekday() - weekday) % 7
    return last_day - timedelta(days=offset)


@lru_cache(maxsize=512)
def _holidays_for_year(year: int, cal: PaymentCalendar) -> frozenset[date]:
    if cal == PaymentCalendar.NONE:
        return frozenset()
    if cal == PaymentCalendar.TARGET:
        easter = _easter_sunday(year)
        return frozenset({
            date(year, 1, 1),
            easter - timedelta(days=2),   # Good Friday
            easter + timedelta(days=1),   # Easter Monday
            date(year, 5, 1),             # Labour Day
            date(year, 12, 25),
            date(year, 12, 26),
        })
    if cal == PaymentCalendar.US_GOVT:
        holidays = {
            _observed_us_holiday(date(year, 1, 1)),    # New Year's Day
            _nth_weekday(year, 1, 0, 3),               # MLK Jr. Day
            _nth_weekday(year, 2, 0, 3),               # Presidents' Day
            _last_weekday(year, 5, 0),                 # Memorial Day
            _observed_us_holiday(date(year, 7, 4)),    # Independence Day
            _nth_weekday(year, 9, 0, 1),               # Labor Day
            _nth_weekday(year, 10, 0, 2),              # Columbus Day
            _observed_us_holiday(date(year, 11, 11)),  # Veterans Day
            _nth_weekday(year, 11, 3, 4),              # Thanksgiving
            _observed_us_holiday(date(year, 12, 25)),  # Christmas
        }
        if year >= 2021:
            holidays.add(_observed_us_holiday(date(year, 6, 19)))  # Juneteenth
        return frozenset(holidays)
    if cal == PaymentCalendar.INDIA_INR:
        return frozenset({
            date(year, 1, 1),
            date(year, 1, 26),   # Republic Day
            date(year, 5, 1),    # Maharashtra Day
            date(year, 8, 15),   # Independence Day
            date(year, 10, 2),   # Gandhi Jayanti
            date(year, 12, 25),  # Christmas
        })
    return frozenset()


def is_business_day(d: date, cal: str | PaymentCalendar) -> bool:
    calendar_enum = normalize_payment_calendar(cal)
    if calendar_enum == PaymentCalendar.NONE:
        return True
    if d.weekday() >= 5:  # Saturday / Sunday
        return False
    return d not in _holidays_for_year(d.year, calendar_enum)


def adjust_date(
    d: date,
    convention: str | BusinessDayConvention,
    cal: str | PaymentCalendar,
) -> date:
    conv = normalize_business_day_convention(convention)
    calendar_enum = normalize_payment_calendar(cal)

    if conv == BusinessDayConvention.UNADJUSTED or calendar_enum == PaymentCalendar.NONE:
        return d

    if conv == BusinessDayConvention.FOLLOWING:
        cur = d
        while not is_business_day(cur, calendar_enum):
            cur += timedelta(days=1)
        return cur

    if conv == BusinessDayConvention.PRECEDING:
        cur = d
        while not is_business_day(cur, calendar_enum):
            cur -= timedelta(days=1)
        return cur

    # MODIFIED_FOLLOWING
    cur = d
    while not is_business_day(cur, calendar_enum):
        cur += timedelta(days=1)
    if cur.month != d.month:
        cur = d
        while not is_business_day(cur, calendar_enum):
            cur -= timedelta(days=1)
    return cur


def add_months(d: date, months: int, preserve_eom: bool = True) -> date:
    """Shift date by `months` (positive or negative) preserving end-of-month if desired."""
    is_eom = d.day == pycal.monthrange(d.year, d.month)[1]
    total_months = d.year * 12 + (d.month - 1) + months
    year, month_zero = divmod(total_months, 12)
    month = month_zero + 1
    max_day = pycal.monthrange(year, month)[1]
    day = max_day if (preserve_eom and is_eom) else min(d.day, max_day)
    return date(year, month, day)
