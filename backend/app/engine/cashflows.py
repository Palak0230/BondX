"""
Deterministic bond cash-flow schedule generation engine.

Supports:
- Annual (1), Semiannual (2), Quarterly (4), Monthly (12), and Zero-Coupon (0).
- Fixed, Zero-Coupon, Floating (index + spread), and Amortizing (Bullet, Linear, Custom) structures.
- Irregular first and final coupon stubs (explicit stub dates or automatic backward scheduling).
- Business-day adjustments and leap-year-aware day-count fractions.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from app.core.exceptions import InvalidFinancialInputError, ScheduleGenerationError
from app.engine.calendar import (
    BusinessDayConvention,
    PaymentCalendar,
    add_months,
    adjust_date,
    normalize_business_day_convention,
    normalize_payment_calendar,
)
from app.engine.day_count import DayCountConvention, normalize_day_count, year_fraction
from app.utils.decimal_utils import to_decimal


class CouponType(str, Enum):
    FIXED = "FIXED"
    ZERO_COUPON = "ZERO_COUPON"
    FLOATING = "FLOATING"
    AMORTIZING = "AMORTIZING"


class AmortizationType(str, Enum):
    BULLET = "BULLET"
    LINEAR = "LINEAR"
    CUSTOM = "CUSTOM"


@dataclass(frozen=True)
class BondTermSheet:
    face_value: Decimal
    redemption_value: Decimal
    issue_date: date
    settlement_date: date
    maturity_date: date
    coupon_rate: Decimal
    coupon_frequency: int
    coupon_type: CouponType = CouponType.FIXED
    floating_spread_bps: Decimal = Decimal("0")
    day_count_convention: DayCountConvention = DayCountConvention.ACT_ACT_ICMA
    business_day_convention: BusinessDayConvention = BusinessDayConvention.MODIFIED_FOLLOWING
    payment_calendar: PaymentCalendar = PaymentCalendar.US_GOVT
    first_coupon_date: Optional[date] = None
    last_coupon_date: Optional[date] = None
    amortization_type: AmortizationType = AmortizationType.BULLET
    amortization_schedule: Optional[List[Dict[str, Any]]] = None
    benchmark_rate: Decimal = Decimal("0")


@dataclass(frozen=True)
class CashFlowItem:
    period_index: int
    payment_date: date
    unadjusted_date: date
    accrual_start_date: date
    accrual_end_date: date
    accrual_fraction: float
    coupon_amount: Decimal
    principal_repayment: Decimal
    total_cash_flow: Decimal
    remaining_principal: Decimal
    is_stub: bool
    ref_start_date: date
    ref_end_date: date


def validate_term_sheet(ts: BondTermSheet) -> None:
    if ts.face_value <= 0:
        raise InvalidFinancialInputError("Face value must be strictly positive.")
    if ts.redemption_value <= 0:
        raise InvalidFinancialInputError("Redemption value must be strictly positive.")
    if ts.maturity_date <= ts.issue_date:
        raise InvalidFinancialInputError("Maturity date must be strictly after issue date.")
    if ts.settlement_date < ts.issue_date:
        raise InvalidFinancialInputError("Settlement date cannot precede issue date.")
    if ts.settlement_date >= ts.maturity_date:
        raise InvalidFinancialInputError("Settlement date must be strictly before maturity date.")
    if ts.coupon_rate < 0:
        raise InvalidFinancialInputError("Coupon rate cannot be negative.")
    if ts.coupon_type == CouponType.ZERO_COUPON:
        if ts.coupon_rate != 0:
            raise InvalidFinancialInputError("Zero-coupon bonds must have a 0.0 coupon rate.")
    else:
        if ts.coupon_frequency not in (1, 2, 4, 12):
            raise InvalidFinancialInputError(
                f"Coupon frequency must be 1, 2, 4, or 12 for coupon-bearing bonds (got {ts.coupon_frequency})."
            )
    if ts.first_coupon_date is not None:
        if not (ts.issue_date < ts.first_coupon_date <= ts.maturity_date):
            raise InvalidFinancialInputError("First coupon date must lie in (issue_date, maturity_date].")
    if ts.last_coupon_date is not None:
        if not (ts.issue_date < ts.last_coupon_date < ts.maturity_date):
            raise InvalidFinancialInputError("Last coupon date must lie in (issue_date, maturity_date).")
        if ts.first_coupon_date is not None and ts.last_coupon_date < ts.first_coupon_date:
            raise InvalidFinancialInputError("Last coupon date cannot precede first coupon date.")


def _generate_unadjusted_dates(ts: BondTermSheet) -> List[tuple[date, bool]]:
    """
    Generate sorted list of (unadjusted_coupon_end_date, is_stub) from issue_date to maturity_date.
    """
    if ts.coupon_type == CouponType.ZERO_COUPON or ts.coupon_frequency == 0:
        return [(ts.maturity_date, False)]

    step_months = 12 // ts.coupon_frequency
    preserve_eom = ts.maturity_date.day >= 28

    # Case 1: Explicit stub dates provided
    if ts.first_coupon_date or ts.last_coupon_date:
        dates: List[tuple[date, bool]] = []
        body_start = ts.first_coupon_date or ts.issue_date
        body_end = ts.last_coupon_date or ts.maturity_date

        # Generate regular dates backward from body_end down to body_start
        regular_desc: List[date] = []
        anchor = body_end
        idx = 0
        while True:
            cand = add_months(anchor, -idx * step_months, preserve_eom=preserve_eom)
            if cand <= body_start:
                break
            regular_desc.append(cand)
            idx += 1

        regular_asc = list(reversed(regular_desc))

        if ts.first_coupon_date is not None:
            expected_prev = add_months(regular_asc[0], -step_months, preserve_eom=preserve_eom) if regular_asc else body_end
            is_first_stub = (
                ts.first_coupon_date != expected_prev
                or add_months(ts.issue_date, step_months, preserve_eom=preserve_eom) != ts.first_coupon_date
            )
            dates.append((ts.first_coupon_date, is_first_stub))

        for d in regular_asc:
            if not dates or d > dates[-1][0]:
                dates.append((d, False))

        if ts.last_coupon_date is not None:
            if not dates or ts.last_coupon_date > dates[-1][0]:
                dates.append((ts.last_coupon_date, False))
            expected_mat = add_months(ts.last_coupon_date, step_months, preserve_eom=preserve_eom)
            dates.append((ts.maturity_date, ts.maturity_date != expected_mat))
        else:
            if not dates or dates[-1][0] != ts.maturity_date:
                dates.append((ts.maturity_date, False))

        return dates

    # Case 2: Backward schedule generation from maturity_date
    desc_dates: List[date] = []
    idx = 0
    while True:
        cand = add_months(ts.maturity_date, -idx * step_months, preserve_eom=preserve_eom)
        if cand <= ts.issue_date:
            break
        desc_dates.append(cand)
        idx += 1

    if not desc_dates:
        raise ScheduleGenerationError("Failed to generate any coupon dates before maturity.")

    asc_dates = list(reversed(desc_dates))
    expected_issue = add_months(asc_dates[0], -step_months, preserve_eom=preserve_eom)
    first_is_stub = expected_issue != ts.issue_date

    result: List[tuple[date, bool]] = []
    for i, d in enumerate(asc_dates):
        result.append((d, first_is_stub if i == 0 else False))
    return result


def _compute_principal_repayments(
    ts: BondTermSheet,
    period_dates: List[date],
) -> List[Decimal]:
    n = len(period_dates)
    if ts.amortization_type == AmortizationType.BULLET:
        repayments = [Decimal("0")] * n
        repayments[-1] = ts.redemption_value
        return repayments

    if ts.amortization_type == AmortizationType.LINEAR:
        per_period = (ts.redemption_value / Decimal(n)).quantize(Decimal("0.000001"))
        repayments = [per_period] * n
        # Reconcile exact total redemption value on final repayment
        diff = ts.redemption_value - sum(repayments)
        repayments[-1] += diff
        return repayments

    # CUSTOM amortization schedule
    if not ts.amortization_schedule:
        raise InvalidFinancialInputError(
            "Custom amortization requires 'amortization_schedule' entries."
        )

    repayments = [Decimal("0")] * n
    date_to_idx = {d: i for i, d in enumerate(period_dates)}

    for entry in ts.amortization_schedule:
        if "period" in entry:
            p_idx = int(entry["period"]) - 1
            if not (0 <= p_idx < n):
                raise InvalidFinancialInputError(f"Amortization period index out of bounds: {entry['period']}.")
        elif "date" in entry:
            target_d = entry["date"] if isinstance(entry["date"], date) else date.fromisoformat(str(entry["date"]))
            if target_d not in date_to_idx:
                raise InvalidFinancialInputError(f"Amortization date {target_d} does not match a payment date.")
            p_idx = date_to_idx[target_d]
        else:
            raise InvalidFinancialInputError("Amortization entry must specify 'period' or 'date'.")

        if "principal_amount" in entry:
            amt = to_decimal(entry["principal_amount"], "principal_amount")
        elif "principal_pct" in entry:
            pct = to_decimal(entry["principal_pct"], "principal_pct")
            amt = ts.redemption_value * (pct / Decimal("100"))
        else:
            raise InvalidFinancialInputError("Amortization entry must specify 'principal_amount' or 'principal_pct'.")

        if amt < 0:
            raise InvalidFinancialInputError("Amortization principal repayment cannot be negative.")
        repayments[p_idx] += amt

    total_rep = sum(repayments)
    if abs(total_rep - ts.redemption_value) > Decimal("0.01"):
        raise InvalidFinancialInputError(
            f"Custom amortization principal sum ({total_rep}) must reconcile with redemption value ({ts.redemption_value})."
        )
    if total_rep != ts.redemption_value:
        repayments[-1] += ts.redemption_value - total_rep
    return repayments


def generate_cashflow_schedule(ts: BondTermSheet) -> List[CashFlowItem]:
    """
    Generate the complete contractual cash-flow schedule from issue_date to maturity_date.

    Guarantees:
    - Strictly ordered unique payment dates.
    - No payment after contractual maturity_date unless explicitly pushed by FOLLOWING adjustment.
    - Total principal repayments reconcile identically with redemption_value.
    """
    validate_term_sheet(ts)
    dcc = normalize_day_count(ts.day_count_convention)
    bdc = normalize_business_day_convention(ts.business_day_convention)
    cal = normalize_payment_calendar(ts.payment_calendar)

    unadj_entries = _generate_unadjusted_dates(ts)
    period_unadj_dates = [d for d, _ in unadj_entries]
    principal_repayments = _compute_principal_repayments(ts, period_unadj_dates)

    step_months = 12 // ts.coupon_frequency if ts.coupon_frequency in (1, 2, 4, 12) else 12
    preserve_eom = ts.maturity_date.day >= 28

    effective_annual_rate = ts.coupon_rate
    if ts.coupon_type == CouponType.FLOATING:
        effective_annual_rate = max(
            Decimal("0"),
            ts.benchmark_rate + ts.coupon_rate + (ts.floating_spread_bps / Decimal("10000")),
        )

    schedule: List[CashFlowItem] = []
    remaining_principal = ts.redemption_value
    prev_unadj = ts.issue_date
    seen_payment_dates: set[date] = set()

    for idx, ((unadj_end, is_stub), principal_repay) in enumerate(zip(unadj_entries, principal_repayments), start=1):
        accrual_start = prev_unadj
        accrual_end = unadj_end

        if accrual_end <= accrual_start:
            raise ScheduleGenerationError(
                f"Invalid accrual period {idx}: start={accrual_start}, end={accrual_end}."
            )

        # Reference period for ACT/ACT ICMA
        if idx == 1 and is_stub:
            ref_end = accrual_end
            ref_start = add_months(ref_end, -step_months, preserve_eom=preserve_eom)
        elif idx == len(unadj_entries) and is_stub:
            ref_start = accrual_start
            ref_end = add_months(ref_start, step_months, preserve_eom=preserve_eom)
        else:
            ref_start = accrual_start
            ref_end = accrual_end

        pay_date = adjust_date(unadj_end, bdc, cal)
        # Ensure UNADJUSTED/PRECEDING never exceed maturity; if FOLLOWING pushes a duplicate, keep strictly monotonic
        if bdc in (BusinessDayConvention.UNADJUSTED, BusinessDayConvention.PRECEDING) and pay_date > ts.maturity_date:
            pay_date = ts.maturity_date

        if pay_date in seen_payment_dates:
            raise ScheduleGenerationError(f"Duplicate payment date detected after business-day adjustment: {pay_date}.")
        if schedule and pay_date <= schedule[-1].payment_date:
            raise ScheduleGenerationError(f"Non-increasing payment date detected: {pay_date}.")
        seen_payment_dates.add(pay_date)

        accrual_frac = year_fraction(
            accrual_start,
            accrual_end,
            dcc,
            frequency=ts.coupon_frequency if ts.coupon_frequency > 0 else 1,
            ref_start=ref_start,
            ref_end=ref_end,
        )

        if ts.coupon_type == CouponType.ZERO_COUPON or ts.coupon_frequency == 0:
            coupon_amt = Decimal("0")
        else:
            # For regular periods under periodic fixed-rate bonds, use accrual_frac * annual_rate * notional
            # Note: under 30/360 or ACT/ACT_ICMA regular periods, accrual_frac == 1 / frequency identically.
            coupon_amt = remaining_principal * effective_annual_rate * Decimal(str(accrual_frac))

        total_cf = coupon_amt + principal_repay
        next_remaining = remaining_principal - principal_repay

        schedule.append(
            CashFlowItem(
                period_index=idx,
                payment_date=pay_date,
                unadjusted_date=unadj_end,
                accrual_start_date=accrual_start,
                accrual_end_date=accrual_end,
                accrual_fraction=accrual_frac,
                coupon_amount=coupon_amt,
                principal_repayment=principal_repay,
                total_cash_flow=total_cf,
                remaining_principal=max(Decimal("0"), next_remaining),
                is_stub=is_stub,
                ref_start_date=ref_start,
                ref_end_date=ref_end,
            )
        )
        remaining_principal = next_remaining
        prev_unadj = unadj_end

    return schedule
