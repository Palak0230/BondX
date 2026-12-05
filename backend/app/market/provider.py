"""
Pluggable Market Data Provider interface and clearly labelled Synthetic Market Data Provider.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta
from typing import List

from app.market.curves import CurvePoint, InterpolationMethod, discount_factor_from_yield


@dataclass(frozen=True)
class SyntheticCurveSpec:
    name: str
    currency: str
    curve_date: date
    interpolation_method: InterpolationMethod
    data_source: str
    is_synthetic: bool
    points: List[CurvePoint]


class MarketDataProvider(ABC):
    """Abstract base interface so synthetic providers can be swapped for live feeds."""

    @abstractmethod
    def get_default_curves(self, as_of: date) -> List[SyntheticCurveSpec]:
        raise NotImplementedError


class SyntheticMarketDataProvider(MarketDataProvider):
    """
    Deterministic synthetic market curve provider for demonstration and testing.
    Explicitly marked `is_synthetic=True` so simulated rates are never confused with live quotes.
    """

    SOURCE_LABEL = "BondX Synthetic Market Provider (Demo)"

    def get_default_curves(self, as_of: date) -> List[SyntheticCurveSpec]:
        def _make_points(tenors_rates: list[tuple[float, str, float]]) -> List[CurvePoint]:
            return [
                CurvePoint(
                    tenor_years=t,
                    tenor_label=lbl,
                    yield_rate=r,
                    discount_factor=discount_factor_from_yield(r, t),
                )
                for t, lbl, r in tenors_rates
            ]

        usd_current = [
            (0.25, "3M", 0.0445),
            (0.50, "6M", 0.0438),
            (1.0, "1Y", 0.0425),
            (2.0, "2Y", 0.0412),
            (3.0, "3Y", 0.0410),
            (5.0, "5Y", 0.0418),
            (7.0, "7Y", 0.0428),
            (10.0, "10Y", 0.0440),
            (20.0, "20Y", 0.0462),
            (30.0, "30Y", 0.0458),
        ]

        usd_prior_month = [
            (t, lbl, r + 0.0022 - (0.0001 * i))
            for i, (t, lbl, r) in enumerate(usd_current)
        ]

        usd_corp_a = [
            (t, lbl, r + 0.0085 + 0.0004 * min(t, 10.0))
            for t, lbl, r in usd_current
        ]

        inr_gsec = [
            (0.25, "3M", 0.0655),
            (0.50, "6M", 0.0662),
            (1.0, "1Y", 0.0670),
            (2.0, "2Y", 0.0675),
            (3.0, "3Y", 0.0680),
            (5.0, "5Y", 0.0686),
            (7.0, "7Y", 0.0692),
            (10.0, "10Y", 0.0698),
            (15.0, "15Y", 0.0708),
            (30.0, "30Y", 0.0715),
        ]

        eur_sov = [
            (0.25, "3M", 0.0295),
            (0.50, "6M", 0.0280),
            (1.0, "1Y", 0.0260),
            (2.0, "2Y", 0.0242),
            (5.0, "5Y", 0.0248),
            (10.0, "10Y", 0.0265),
            (20.0, "20Y", 0.0285),
            (30.0, "30Y", 0.0280),
        ]

        return [
            SyntheticCurveSpec(
                name="USD Treasury Benchmark (Synthetic)",
                currency="USD",
                curve_date=as_of,
                interpolation_method=InterpolationMethod.LINEAR,
                data_source=self.SOURCE_LABEL,
                is_synthetic=True,
                points=_make_points(usd_current),
            ),
            SyntheticCurveSpec(
                name="USD Treasury - Prior Month Snapshot (Synthetic)",
                currency="USD",
                curve_date=as_of - timedelta(days=30),
                interpolation_method=InterpolationMethod.LINEAR,
                data_source=self.SOURCE_LABEL,
                is_synthetic=True,
                points=_make_points(usd_prior_month),
            ),
            SyntheticCurveSpec(
                name="USD IG Corporate A-Rated (Synthetic)",
                currency="USD",
                curve_date=as_of,
                interpolation_method=InterpolationMethod.LOG_LINEAR_DF,
                data_source=self.SOURCE_LABEL,
                is_synthetic=True,
                points=_make_points(usd_corp_a),
            ),
            SyntheticCurveSpec(
                name="INR Sovereign G-Sec (Synthetic)",
                currency="INR",
                curve_date=as_of,
                interpolation_method=InterpolationMethod.LINEAR,
                data_source=self.SOURCE_LABEL,
                is_synthetic=True,
                points=_make_points(inr_gsec),
            ),
            SyntheticCurveSpec(
                name="EUR Sovereign Benchmark (Synthetic)",
                currency="EUR",
                curve_date=as_of,
                interpolation_method=InterpolationMethod.LOG_LINEAR_DF,
                data_source=self.SOURCE_LABEL,
                is_synthetic=True,
                points=_make_points(eur_sov),
            ),
        ]
