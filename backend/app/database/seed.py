"""
Idempotent database seeding with clearly labelled synthetic fixed-income instruments,
market yield curves, sample portfolio, and baseline calculation history.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import UserRole, hash_password
from app.core.logging import get_logger
from app.market.provider import SyntheticMarketDataProvider
from app.models.bond import Bond
from app.models.market import MarketObservation, YieldCurve
from app.models.portfolio import Portfolio, PortfolioHolding
from app.models.user import User
from app.schemas.bond import BondCreate
from app.schemas.pricing import PriceCalculationRequest
from app.services.bond_service import create_bond
from app.services.pricing_service import calculate_price_and_record

logger = get_logger(__name__)


def seed_database(db: Session) -> dict[str, int]:
    """Seed synthetic demonstration data if the database is empty."""
    existing_bonds = int(db.scalar(select(func.count(Bond.id))) or 0)
    existing_curves = int(db.scalar(select(func.count(YieldCurve.id))) or 0)
    existing_users = int(db.scalar(select(func.count(User.id))) or 0)

    if existing_users == 0:
        demo_users = [
            User(
                email="admin@bondx.io",
                full_name="Platform Admin",
                hashed_password=hash_password("Admin@BondX2026"),
                role=UserRole.ADMIN.value,
                is_active=True,
            ),
            User(
                email="quant@bondx.io",
                full_name="Senior Quant Analyst",
                hashed_password=hash_password("Quant@BondX2026"),
                role=UserRole.QUANT_ANALYST.value,
                is_active=True,
            ),
            User(
                email="viewer@bondx.io",
                full_name="Risk Auditor (Viewer)",
                hashed_password=hash_password("Viewer@BondX2026"),
                role=UserRole.VIEWER.value,
                is_active=True,
            ),
        ]
        db.add_all(demo_users)
        db.commit()

    bonds_created = 0
    curves_created = 0
    portfolios_created = 0

    if existing_curves == 0:
        provider = SyntheticMarketDataProvider()
        for spec in provider.get_default_curves(date(2026, 12, 1)):
            curve = YieldCurve(
                name=spec.name,
                currency=spec.currency,
                curve_date=spec.curve_date,
                interpolation_method=spec.interpolation_method.value,
                data_source=spec.data_source,
                is_synthetic=spec.is_synthetic,
            )
            db.add(curve)
            db.flush()
            for pt in spec.points:
                db.add(
                    MarketObservation(
                        yield_curve_id=curve.id,
                        tenor_years=Decimal(str(pt.tenor_years)),
                        tenor_label=pt.tenor_label,
                        yield_rate=Decimal(str(pt.yield_rate)),
                        discount_factor=Decimal(str(round(pt.discount_factor, 12))),
                    )
                )
            curves_created += 1
        db.commit()

    if existing_bonds == 0:
        sample_bonds = [
            BondCreate(
                isin="SYN-UST-10Y-001",
                bond_name="US Treasury 4.25% 2036 (Synthetic)",
                issuer_name="US Department of the Treasury (Synthetic)",
                currency="USD",
                bond_type="GOVERNMENT",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 2, 15),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2036, 2, 15),
                coupon_rate=Decimal("0.0425"),
                coupon_frequency=2,
                coupon_type="FIXED",
                market_yield=Decimal("0.0440"),
                day_count_convention="ACT/ACT_ICMA",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Synthetic 10Y benchmark Treasury note (discount valuation).",
            ),
            BondCreate(
                isin="SYN-UST-02Y-002",
                bond_name="US Treasury 4.75% 2028 (Synthetic)",
                issuer_name="US Department of the Treasury (Synthetic)",
                currency="USD",
                bond_type="GOVERNMENT",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 5, 15),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2028, 5, 15),
                coupon_rate=Decimal("0.0475"),
                coupon_frequency=2,
                coupon_type="FIXED",
                market_yield=Decimal("0.0412"),
                day_count_convention="ACT/ACT_ICMA",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Synthetic 2Y Treasury trading at a premium.",
            ),
            BondCreate(
                isin="SYN-CORP-AAPL-003",
                bond_name="Apex Tech Corp 5.60% 2033 (Synthetic)",
                issuer_name="Apex Tech Corporation (Synthetic)",
                currency="USD",
                bond_type="CORPORATE",
                face_value=Decimal("1000"),
                redemption_value=Decimal("1000"),
                issue_date=date(2025, 9, 1),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2033, 9, 1),
                coupon_rate=Decimal("0.0560"),
                coupon_frequency=2,
                coupon_type="FIXED",
                market_yield=Decimal("0.0515"),
                day_count_convention="30/360_US",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Synthetic IG corporate bond using 30/360 US convention.",
            ),
            BondCreate(
                isin="SYN-ZERO-10Y-004",
                bond_name="US Treasury Zero-Coupon STRIPS 2036 (Synthetic)",
                issuer_name="US Department of the Treasury (Synthetic)",
                currency="USD",
                bond_type="GOVERNMENT",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 1, 15),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2036, 1, 15),
                coupon_rate=Decimal("0.0"),
                coupon_frequency=0,
                coupon_type="ZERO_COUPON",
                market_yield=Decimal("0.0465"),
                day_count_convention="ACT/ACT_ISDA",
                business_day_convention="UNADJUSTED",
                payment_calendar="NONE",
                is_synthetic=True,
                notes="Synthetic zero-coupon deep discount bond.",
            ),
            BondCreate(
                isin="SYN-INR-GSEC-005",
                bond_name="India Sovereign G-Sec 7.18% 2033 (Synthetic)",
                issuer_name="Government of India (Synthetic)",
                currency="INR",
                bond_type="GOVERNMENT",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2025, 8, 14),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2033, 8, 14),
                coupon_rate=Decimal("0.0718"),
                coupon_frequency=2,
                coupon_type="FIXED",
                market_yield=Decimal("0.0695"),
                day_count_convention="30E/360",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="INDIA_INR",
                is_synthetic=True,
                notes="Synthetic INR sovereign benchmark.",
            ),
            BondCreate(
                isin="SYN-INR-CORP-006",
                bond_name="Bharat Infra Finance 8.40% 2031 (Synthetic)",
                issuer_name="Bharat Infra Finance Ltd (Synthetic)",
                currency="INR",
                bond_type="CORPORATE",
                face_value=Decimal("1000"),
                redemption_value=Decimal("1000"),
                issue_date=date(2025, 4, 1),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2031, 4, 1),
                coupon_rate=Decimal("0.0840"),
                coupon_frequency=4,
                coupon_type="FIXED",
                market_yield=Decimal("0.0790"),
                day_count_convention="ACT/365F",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="INDIA_INR",
                is_synthetic=True,
                notes="Quarterly-pay corporate debenture using ACT/365 Fixed.",
            ),
            BondCreate(
                isin="SYN-EUR-BUND-007",
                bond_name="Eurozone Benchmark 2.60% 2036 (Synthetic)",
                issuer_name="Euro Sovereign Debt Agency (Synthetic)",
                currency="EUR",
                bond_type="GOVERNMENT",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 1, 15),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2036, 1, 15),
                coupon_rate=Decimal("0.0260"),
                coupon_frequency=1,
                coupon_type="FIXED",
                market_yield=Decimal("0.0265"),
                day_count_convention="ACT/ACT_ICMA",
                business_day_convention="FOLLOWING",
                payment_calendar="TARGET",
                is_synthetic=True,
                notes="Annual-pay EUR sovereign bond with TARGET calendar.",
            ),
            BondCreate(
                isin="SYN-FRN-SOFR-008",
                bond_name="Global Bank Floating Note SOFR+135bps 2030 (Synthetic)",
                issuer_name="Global Bank Holdings (Synthetic)",
                currency="USD",
                bond_type="CORPORATE",
                face_value=Decimal("1000"),
                redemption_value=Decimal("1000"),
                issue_date=date(2026, 3, 15),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2030, 3, 15),
                coupon_rate=Decimal("0.0420"),
                coupon_frequency=4,
                coupon_type="FLOATING",
                floating_spread_bps=Decimal("135"),
                benchmark_index="SOFR",
                market_yield=Decimal("0.0545"),
                day_count_convention="ACT/360",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Synthetic quarterly floating-rate note using ACT/360.",
            ),
            BondCreate(
                isin="SYN-STUB-IRR-009",
                bond_name="Meridian Energy 5.85% Irregular Stub 2032 (Synthetic)",
                issuer_name="Meridian Energy Corp (Synthetic)",
                currency="USD",
                bond_type="CORPORATE",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 3, 20),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2032, 6, 15),
                first_coupon_date=date(2026, 6, 15),
                coupon_rate=Decimal("0.0585"),
                coupon_frequency=2,
                coupon_type="FIXED",
                market_yield=Decimal("0.0540"),
                day_count_convention="ACT/ACT_ICMA",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Synthetic bond with irregular short first coupon stub.",
            ),
            BondCreate(
                isin="SYN-AMORT-ABS-010",
                bond_name="Pacific Rail Amortizing 6.10% 2031 (Synthetic)",
                issuer_name="Pacific Rail Infrastructure (Synthetic)",
                currency="USD",
                bond_type="CORPORATE",
                face_value=Decimal("1000"),
                redemption_value=Decimal("1000"),
                issue_date=date(2026, 1, 15),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2031, 1, 15),
                coupon_rate=Decimal("0.0610"),
                coupon_frequency=2,
                coupon_type="AMORTIZING",
                amortization_type="LINEAR",
                market_yield=Decimal("0.0560"),
                day_count_convention="30/360_US",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Linear principal amortization over 10 semiannual periods.",
            ),
            BondCreate(
                isin="SYN-MTH-MBS-011",
                bond_name="Metro Housing Monthly 5.25% 2029 (Synthetic)",
                issuer_name="Metro Housing Trust (Synthetic)",
                currency="USD",
                bond_type="CORPORATE",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 1, 1),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2029, 1, 1),
                coupon_rate=Decimal("0.0525"),
                coupon_frequency=12,
                coupon_type="FIXED",
                market_yield=Decimal("0.0495"),
                day_count_convention="30/360_US",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Monthly-pay fixed-rate bond.",
            ),
            BondCreate(
                isin="SYN-LONG-30Y-012",
                bond_name="US Treasury 30Y 4.50% 2056 (Synthetic)",
                issuer_name="US Department of the Treasury (Synthetic)",
                currency="USD",
                bond_type="GOVERNMENT",
                face_value=Decimal("100"),
                redemption_value=Decimal("100"),
                issue_date=date(2026, 5, 15),
                settlement_date=date(2026, 12, 5),
                maturity_date=date(2056, 5, 15),
                coupon_rate=Decimal("0.0450"),
                coupon_frequency=2,
                coupon_type="FIXED",
                market_yield=Decimal("0.0458"),
                day_count_convention="ACT/ACT_ICMA",
                business_day_convention="MODIFIED_FOLLOWING",
                payment_calendar="US_GOVT",
                is_synthetic=True,
                notes="Long-duration 30Y Treasury bond for convexity demonstration.",
            ),
        ]

        created_bonds = []
        for item in sample_bonds:
            b = create_bond(db, item)
            created_bonds.append(b)
            bonds_created += 1

        # Record initial pricing calculations for Overview telemetry
        for b in created_bonds[:5]:
            calculate_price_and_record(db, PriceCalculationRequest(bond_id=b.id))

        # Seed default portfolio
        if created_bonds:
            portfolio = Portfolio(
                name="Core Fixed Income Benchmark (Synthetic)",
                description="Seeded institutional multi-duration synthetic bond portfolio.",
                base_currency="USD",
            )
            db.add(portfolio)
            db.flush()
            quantities = [Decimal("1000"), Decimal("1500"), Decimal("200"), Decimal("1200"), Decimal("800")]
            for b, qty in zip(created_bonds[:5], quantities):
                db.add(PortfolioHolding(portfolio_id=portfolio.id, bond_id=b.id, quantity=qty))
            db.commit()
            portfolios_created = 1

    logger.info(
        f"Seed complete: bonds_created={bonds_created}, curves_created={curves_created}, portfolios_created={portfolios_created}"
    )
    return {
        "bonds_created": bonds_created,
        "curves_created": curves_created,
        "portfolios_created": portfolios_created,
    }
