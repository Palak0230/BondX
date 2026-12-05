from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Bond(Base):
    __tablename__ = "bonds"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    isin: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    bond_name: Mapped[str] = mapped_column(String(200), nullable=False)
    issuer_id: Mapped[int | None] = mapped_column(ForeignKey("issuers.id", ondelete="SET NULL"), nullable=True)
    issuer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    bond_type: Mapped[str] = mapped_column(String(32), nullable=False, default="GOVERNMENT")

    face_value: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=Decimal("100.000000"))
    redemption_value: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=Decimal("100.000000"))

    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    settlement_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)

    coupon_rate: Mapped[Decimal] = mapped_column(Numeric(14, 8), nullable=False, default=Decimal("0.0"))
    coupon_frequency: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    coupon_type: Mapped[str] = mapped_column(String(24), nullable=False, default="FIXED")
    floating_spread_bps: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=Decimal("0.0"))
    benchmark_index: Mapped[str | None] = mapped_column(String(48), nullable=True)

    market_yield: Mapped[Decimal] = mapped_column(Numeric(14, 8), nullable=False, default=Decimal("0.05"))
    day_count_convention: Mapped[str] = mapped_column(String(24), nullable=False, default="ACT/ACT_ICMA")
    business_day_convention: Mapped[str] = mapped_column(String(24), nullable=False, default="MODIFIED_FOLLOWING")
    payment_calendar: Mapped[str] = mapped_column(String(24), nullable=False, default="US_GOVT")

    first_coupon_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_coupon_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    amortization_type: Mapped[str] = mapped_column(String(24), nullable=False, default="BULLET")
    amortization_schedule: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)

    is_callable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    call_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    first_call_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_puttable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    put_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)

    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Latest cached valuation summary for Explorer table
    last_clean_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    last_dirty_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    issuer_rel = relationship("Issuer", back_populates="bonds")
    cashflows = relationship("CashFlowSchedule", back_populates="bond", cascade="all, delete-orphan")
    calculations = relationship("PricingCalculation", back_populates="bond", cascade="all, delete-orphan")
    holdings = relationship("PortfolioHolding", back_populates="bond", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_bonds_currency_type", "currency", "bond_type"),
        Index("ix_bonds_maturity_date", "maturity_date"),
        Index("ix_bonds_issuer_name", "issuer_name"),
    )
