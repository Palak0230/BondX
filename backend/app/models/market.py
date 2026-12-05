from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class YieldCurve(Base):
    __tablename__ = "yield_curves"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    curve_date: Mapped[date] = mapped_column(Date, nullable=False)
    interpolation_method: Mapped[str] = mapped_column(String(32), nullable=False, default="LINEAR")
    data_source: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        default="BondX Synthetic Market Provider (Demo)",
    )
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    observations = relationship(
        "MarketObservation",
        back_populates="yield_curve",
        cascade="all, delete-orphan",
        order_by="MarketObservation.tenor_years",
    )

    __table_args__ = (
        Index("ix_yield_curves_currency_date", "currency", "curve_date"),
    )


class MarketObservation(Base):
    __tablename__ = "market_observations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    yield_curve_id: Mapped[int] = mapped_column(
        ForeignKey("yield_curves.id", ondelete="CASCADE"),
        nullable=False,
    )
    tenor_years: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    tenor_label: Mapped[str] = mapped_column(String(16), nullable=False)
    yield_rate: Mapped[Decimal] = mapped_column(Numeric(14, 8), nullable=False)
    discount_factor: Mapped[Decimal] = mapped_column(Numeric(18, 12), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    yield_curve = relationship("YieldCurve", back_populates="observations")

    __table_args__ = (
        Index("ix_market_obs_curve_tenor", "yield_curve_id", "tenor_years"),
    )
