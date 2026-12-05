"""
High-throughput vectorized batch pricing engine using contiguous NumPy arrays.

Designed to price 10,000 - 50,000+ bonds deterministically while preserving parity
with the scalar reference pricer and isolating per-record validation failures.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from app.engine.calendar import (
    BusinessDayConvention,
    PaymentCalendar,
    normalize_business_day_convention,
    normalize_payment_calendar,
)
from app.engine.cashflows import (
    AmortizationType,
    BondTermSheet,
    CouponType,
    generate_cashflow_schedule,
)
from app.engine.day_count import normalize_day_count
from app.engine.pricer import _compute_time_periods_and_accrued, price_bond_raw
from app.utils.decimal_utils import ensure_finite, quantize_decimal, to_decimal


@dataclass(frozen=True)
class BatchBondRecord:
    index: int
    identifier: str
    term_sheet: BondTermSheet
    market_yield: float


@dataclass(frozen=True)
class BatchPricingResultItem:
    index: int
    identifier: str
    status: str  # SUCCESS | FAILED
    clean_price: Optional[Decimal] = None
    dirty_price: Optional[Decimal] = None
    accrued_interest: Optional[Decimal] = None
    market_yield: Optional[float] = None
    error_message: Optional[str] = None


def parse_bond_record(index: int, raw: Dict[str, Any]) -> BatchBondRecord:
    """Validate and construct a BatchBondRecord from a dictionary or CSV row."""
    identifier = str(raw.get("isin") or raw.get("bond_id") or raw.get("bond_name") or f"ROW-{index + 1}").strip()

    def _parse_date(val: Any, name: str) -> date:
        if isinstance(val, date):
            return val
        if not val:
            raise ValueError(f"Missing required date '{name}'.")
        return date.fromisoformat(str(val).strip())

    def _opt_date(val: Any) -> Optional[date]:
        if val is None or str(val).strip() == "":
            return None
        if isinstance(val, date):
            return val
        return date.fromisoformat(str(val).strip())

    coupon_type_raw = str(raw.get("coupon_type", "FIXED")).strip().upper()
    coupon_type = CouponType(coupon_type_raw)

    amort_raw = str(raw.get("amortization_type", "BULLET")).strip().upper()
    amort_type = AmortizationType(amort_raw)

    face_val = to_decimal(raw.get("face_value", 100), "face_value")
    redemption_val = to_decimal(raw.get("redemption_value", face_val), "redemption_value")
    coupon_rate = to_decimal(raw.get("coupon_rate", 0), "coupon_rate")
    freq = int(raw.get("coupon_frequency", 0 if coupon_type == CouponType.ZERO_COUPON else 2))
    mkt_yield = ensure_finite(float(raw["market_yield"]), "market_yield")

    ts = BondTermSheet(
        face_value=face_val,
        redemption_value=redemption_val,
        issue_date=_parse_date(raw.get("issue_date"), "issue_date"),
        settlement_date=_parse_date(raw.get("settlement_date"), "settlement_date"),
        maturity_date=_parse_date(raw.get("maturity_date"), "maturity_date"),
        coupon_rate=coupon_rate,
        coupon_frequency=freq,
        coupon_type=coupon_type,
        floating_spread_bps=to_decimal(raw.get("floating_spread_bps", 0), "floating_spread_bps"),
        day_count_convention=normalize_day_count(str(raw.get("day_count_convention", "ACT/ACT_ICMA"))),
        business_day_convention=normalize_business_day_convention(
            str(raw.get("business_day_convention", "MODIFIED_FOLLOWING"))
        ),
        payment_calendar=normalize_payment_calendar(str(raw.get("payment_calendar", "US_GOVT"))),
        first_coupon_date=_opt_date(raw.get("first_coupon_date")),
        last_coupon_date=_opt_date(raw.get("last_coupon_date")),
        amortization_type=amort_type,
    )
    return BatchBondRecord(index=index, identifier=identifier, term_sheet=ts, market_yield=mkt_yield)


def price_batch_reference(
    records: Sequence[Dict[str, Any]],
    *,
    output_precision: int = 6,
) -> List[BatchPricingResultItem]:
    """Simple reference loop implementation (used for correctness cross-check and baseline benchmarking)."""
    results: List[BatchPricingResultItem] = []
    for idx, raw in enumerate(records):
        ident = str(raw.get("isin") or raw.get("bond_id") or raw.get("bond_name") or f"ROW-{idx + 1}")
        try:
            rec = parse_bond_record(idx, raw)
            dirty, clean, accrued, _, _ = price_bond_raw(rec.term_sheet, rec.market_yield)
            accrued_dec = quantize_decimal(Decimal(str(accrued)), output_precision)
            dirty_dec = quantize_decimal(Decimal(str(dirty)), output_precision)
            clean_dec = dirty_dec - accrued_dec
            results.append(
                BatchPricingResultItem(
                    index=idx,
                    identifier=rec.identifier,
                    status="SUCCESS",
                    clean_price=clean_dec,
                    dirty_price=dirty_dec,
                    accrued_interest=accrued_dec,
                    market_yield=rec.market_yield,
                )
            )
        except Exception as exc:
            results.append(
                BatchPricingResultItem(
                    index=idx,
                    identifier=ident,
                    status="FAILED",
                    error_message=str(exc),
                )
            )
    return results


def price_batch_vectorized_kernel(
    cashflows_matrix: np.ndarray,
    periods_matrix: np.ndarray,
    yields: np.ndarray,
    compounding_freqs: np.ndarray,
    accrued_array: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Pure SIMD-vectorized NumPy DCF discounting kernel for M padded schedules of max length P.
    Zero-padded cash flows contribute 0 to the sum.
    """
    bases = 1.0 + (yields / compounding_freqs)
    dfs = np.power(bases[:, None], -periods_matrix)
    dirty_prices = np.einsum("ij,ij->i", cashflows_matrix, dfs)
    clean_prices = dirty_prices - accrued_array
    return dirty_prices, clean_prices


def price_batch_optimized(
    records: Sequence[Dict[str, Any]],
    *,
    output_precision: int = 6,
) -> List[BatchPricingResultItem]:
    """
    Optimized batch pricing engine:
    1. Parses and validates each record independently (isolating failures).
    2. Caches generated cash-flow schedules keyed by structural schedule tuple to avoid redundant date arithmetic.
    3. Packs cash flows and period exponents into contiguous NumPy float64 arrays and runs vectorized discounting.
    """
    results: List[Optional[BatchPricingResultItem]] = [None] * len(records)
    valid_entries: List[tuple[BatchBondRecord, List[tuple[float, float]], float, int]] = []
    schedule_cache: Dict[tuple, tuple[List[tuple[float, float]], float, int]] = {}

    for idx, raw in enumerate(records):
        ident = str(raw.get("isin") or raw.get("bond_id") or raw.get("bond_name") or f"ROW-{idx + 1}")
        try:
            rec = parse_bond_record(idx, raw)
            ts = rec.term_sheet
            m = ts.coupon_frequency if ts.coupon_frequency in (1, 2, 4, 12) else 2
            if 1.0 + rec.market_yield / m <= 0.0:
                raise ValueError(f"Yield ({rec.market_yield}) violates 1 + y/m > 0.")

            cache_key = (
                ts.face_value,
                ts.redemption_value,
                ts.issue_date,
                ts.settlement_date,
                ts.maturity_date,
                ts.coupon_rate,
                ts.coupon_frequency,
                ts.coupon_type,
                ts.floating_spread_bps,
                ts.day_count_convention,
                ts.business_day_convention,
                ts.payment_calendar,
                ts.first_coupon_date,
                ts.last_coupon_date,
                ts.amortization_type,
            )

            if cache_key in schedule_cache:
                cf_pairs, accrued, m_cached = schedule_cache[cache_key]
            else:
                sched = generate_cashflow_schedule(ts)
                cf_times, accrued = _compute_time_periods_and_accrued(ts, sched, m)
                cf_pairs = [(float(cf.total_cash_flow), float(t)) for cf, t in cf_times]
                m_cached = m
                if ts.amortization_schedule is None:
                    schedule_cache[cache_key] = (cf_pairs, accrued, m_cached)

            valid_entries.append((rec, cf_pairs, accrued, m_cached))
        except Exception as exc:
            results[idx] = BatchPricingResultItem(
                index=idx,
                identifier=ident,
                status="FAILED",
                error_message=str(exc),
            )

    if valid_entries:
        n_valid = len(valid_entries)
        max_len = max(len(item[1]) for item in valid_entries)

        cf_mat = np.zeros((n_valid, max_len), dtype=np.float64)
        t_mat = np.zeros((n_valid, max_len), dtype=np.float64)
        y_arr = np.empty(n_valid, dtype=np.float64)
        m_arr = np.empty(n_valid, dtype=np.float64)
        acc_arr = np.empty(n_valid, dtype=np.float64)

        for row_i, (rec, cf_pairs, accrued, m_val) in enumerate(valid_entries):
            k = len(cf_pairs)
            for col_j, (cf_amt, t_val) in enumerate(cf_pairs):
                cf_mat[row_i, col_j] = cf_amt
                t_mat[row_i, col_j] = t_val
            y_arr[row_i] = rec.market_yield
            m_arr[row_i] = float(m_val)
            acc_arr[row_i] = accrued

        dirty_arr, _ = price_batch_vectorized_kernel(cf_mat, t_mat, y_arr, m_arr, acc_arr)

        for row_i, (rec, _, accrued, _) in enumerate(valid_entries):
            dirty_val = float(dirty_arr[row_i])
            if not np.isfinite(dirty_val):
                results[rec.index] = BatchPricingResultItem(
                    index=rec.index,
                    identifier=rec.identifier,
                    status="FAILED",
                    error_message="Non-finite valuation result.",
                )
                continue
            accrued_dec = quantize_decimal(Decimal(str(accrued)), output_precision)
            dirty_dec = quantize_decimal(Decimal(str(dirty_val)), output_precision)
            clean_dec = dirty_dec - accrued_dec
            results[rec.index] = BatchPricingResultItem(
                index=rec.index,
                identifier=rec.identifier,
                status="SUCCESS",
                clean_price=clean_dec,
                dirty_price=dirty_dec,
                accrued_interest=accrued_dec,
                market_yield=rec.market_yield,
            )

    return [r for r in results if r is not None]
